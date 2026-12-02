import path from "node:path";
import { anonimizar } from "@/lib/anonimizar";
import { armarHistorial } from "@/lib/historial";
import { VERSION_AVISO } from "@/lib/perfil";
import { validarCuerpo, type MensajeValido } from "@/lib/validar";
import { ejecutarPython, mensajeAlumno, soltarCupo, tomarCupo } from "@/lib/pluma-proceso";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
export const maxDuration = 120;

const RESPONDER =
  process.env.PLUMA_SCRIPT ??
  path.resolve(process.cwd(), "..", "workflow/arquitectura/material/responder_pluma.py");

type Pasaje = { page: number; title: string };
type Respuesta = {
  texto?: string;
  pasajes?: Pasaje[];
  latencia_ms?: number;
  prueba?: unknown;
};

const textHeaders = {
  "Content-Type": "text/plain; charset=utf-8",
  "Cache-Control": "no-cache",
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const OCUPADA = "Pluma está ocupada, intenta en unos segundos";

export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return new Response("Cuerpo inválido", { status: 400 });
  }
  const validado = validarCuerpo(body);
  if (!validado.ok) return new Response("Cuerpo inválido", { status: 400 });

  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new Response("Entra con tu correo de la universidad", { status: 401 });
  const { data: perfil, error: errorPerfil } = await supabase
    .from("perfiles")
    .select("consentimiento_en, consentimiento_version, rol, es_demo")
    .eq("user_id", user.id)
    .maybeSingle();
  if (errorPerfil) {
    console.error("chat perfil", errorPerfil.code);
    return new Response("No se pudo abrir el chat", { status: 500 });
  }
  if (!perfil?.consentimiento_en || perfil.consentimiento_version !== VERSION_AVISO) {
    return new Response("Falta aceptar el aviso", { status: 403 });
  }
  if (!tomarCupo()) return new Response(OCUPADA, { status: 429 });

  try {
    const escritura = crearServicio() ?? supabase;
    const { data: curso, error: errorCurso } = await supabase.from("cursos").select("id").limit(1).maybeSingle();
    if (errorCurso || !curso) return new Response("No hay curso configurado", { status: 500 });

    let sesionId = UUID.test(validado.sesionId) ? validado.sesionId : crypto.randomUUID();
    const { data: propia, error: errorPropia } = await supabase
      .from("sesiones")
      .select("id")
      .eq("id", sesionId)
      .eq("user_id", user.id)
      .maybeSingle();
    if (errorPropia) {
      console.error("chat sesion", errorPropia.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }
    if (!propia) {
      const fila = {
        id: sesionId,
        user_id: user.id,
        curso_id: curso.id,
        de_docente: perfil.rol === "docente",
        de_demo: perfil.es_demo === true,
      };
      const { error } = await supabase.from("sesiones").insert(fila);
      if (error) {
        sesionId = crypto.randomUUID();
        const retry = await supabase.from("sesiones").insert({ ...fila, id: sesionId });
        if (retry.error) return new Response("No se pudo abrir la conversación", { status: 500 });
      }
    }

    const { data: previos, error: errorPrevios } = await supabase
      .from("turnos")
      .select("rol, texto_anonimizado")
      .eq("sesion_id", sesionId)
      .order("creado", { ascending: false })
      .limit(19);
    if (errorPrevios) console.error("chat historial", errorPrevios.code);
    const ultimo = validado.messages.at(-1)!;
    const regenerar = validado.regenerar;
    const historial: MensajeValido[] = armarHistorial(previos ?? [], ultimo.content, regenerar);
    if (regenerar && (historial.at(-1)?.role !== "user" || historial.at(-1)?.content !== anonimizar(ultimo.content))) {
      return new Response("No hay una respuesta que regenerar", { status: 400 });
    }

    const { data: reservado, error: errorReserva } = await supabase.rpc("reservar_uso");
    if (errorReserva) {
      console.error("chat cupo", errorReserva.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }
    if (reservado !== true) return new Response("Llegaste al máximo de mensajes de esta hora", { status: 429 });

    const { data: prueba, error: errorPrueba } = await supabase.rpc("leer_prueba", { p_sesion: sesionId });
    if (errorPrueba) console.error("chat leer_prueba", errorPrueba.code);

    return await responder(historial, req.signal, sesionId, estadoDe(prueba), async (respuesta) => {
      if (!regenerar) {
        const usuario = await escritura.from("turnos").insert({
          sesion_id: sesionId,
          rol: "user",
          texto_anonimizado: anonimizar(ultimo.content),
        });
        if (usuario.error) console.error("chat turno alumno", usuario.error.code);
      }
      const asistente = await escritura.from("turnos").insert({
        sesion_id: sesionId,
        rol: "assistant",
        texto_anonimizado: anonimizar(respuesta.texto ?? ""),
        paginas_recuperadas: respuesta.pasajes ?? [],
        latencia_ms: respuesta.latencia_ms ?? null,
      });
      if (asistente.error) console.error("chat turno pluma", asistente.error.code);
      if (respuesta.prueba) {
        const guardada = await supabase.rpc("guardar_prueba", {
          p_sesion: sesionId,
          p_estado: respuesta.prueba,
          p_version: versionDe(prueba),
        });
        if (guardada.error) {
          console.error("chat guardar_prueba", guardada.error.code);
          respuesta.texto = `${respuesta.texto ?? ""}\n\nNo pude guardar el avance de la prueba.`;
        }
      }
    });
  } finally {
    soltarCupo();
  }
}

async function responder(
  messages: MensajeValido[],
  signal: AbortSignal,
  sesionId: string,
  prueba: unknown,
  guardar: (respuesta: Respuesta) => Promise<void>,
) {
  const salida = await ejecutarPython(RESPONDER, JSON.stringify({ messages, prueba: prueba ?? null }), signal);
  if (salida.errorArranque) console.error("chat arranque", salida.errorArranque);
  if (signal.aborted) return new Response(null, { status: 499 });
  if (salida.code !== 0 || !salida.stdout.trim()) {
    console.error("chat python", salida.code);
    return new Response(mensajeAlumno(salida.code), { status: 500 });
  }
  let data: Respuesta;
  try {
    data = JSON.parse(salida.stdout) as Respuesta;
  } catch {
    console.error("chat json");
    return new Response(mensajeAlumno(salida.code), { status: 500 });
  }
  const texto = data.texto ?? "";
  if (!texto.trim()) return new Response(mensajeAlumno(salida.code), { status: 500 });
  await guardar(data);
  const encoder = new TextEncoder();
  const tokens = (data.texto ?? "").match(/\S+\s*|\s+/g) ?? [data.texto ?? ""];
  const stream = new ReadableStream({
    async start(controller) {
      for (const token of tokens) {
        if (signal.aborted) break;
        controller.enqueue(encoder.encode(token));
        await new Promise((r) => setTimeout(r, 12));
      }
      controller.close();
    },
  });
  return new Response(stream, { headers: { ...textHeaders, "x-sesion-id": sesionId } });
}

function estadoDe(prueba: unknown): unknown {
  if (prueba && typeof prueba === "object" && "estado" in prueba) return prueba.estado;
  return prueba;
}

function versionDe(prueba: unknown): number | null {
  if (prueba && typeof prueba === "object" && "version" in prueba) {
    const version = Number((prueba as { version: unknown }).version);
    return Number.isFinite(version) ? version : null;
  }
  return null;
}
