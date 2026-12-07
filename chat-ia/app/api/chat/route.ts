import path from "node:path";
import { anonimizar, anonimizarDatos } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import { armarHistorial } from "@/lib/historial";
import { validarCuerpo, type MensajeValido } from "@/lib/validar";
import { ejecutarPython, mensajeAlumno, soltarCupo, tomarCupo } from "@/lib/pluma-proceso";
import { abrirFlujo, usarServidor } from "@/lib/pluma-servicio";
import { cupoUnico } from "@/lib/cupo";
import { trasReemplazo } from "@/lib/reemplazo";
import type { Json } from "@/lib/supabase/database.types";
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
  politica?: string;
};

// Si la base aún no tiene la columna nueva (migración pendiente), PostgREST
// responde PGRST204 o 42703: se guarda el turno sin ella en vez de perderlo.
const COLUMNA_FALTANTE = new Set(["PGRST204", "42703"]);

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
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;
  const { data: perfil, error: errorPerfil } = await supabase
    .from("perfiles")
    .select("rol, es_demo")
    .eq("user_id", user.id)
    .maybeSingle();
  if (errorPerfil) {
    console.error("chat perfil", errorPerfil.code);
    return new Response("No se pudo abrir el chat", { status: 500 });
  }
  if (!tomarCupo()) return new Response(OCUPADA, { status: 429 });
  const cupo = cupoUnico(soltarCupo);

  try {
    const servicio = crearServicio();
    const escritura = servicio ?? supabase;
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
        de_docente: perfil?.rol === "docente",
        de_demo: perfil?.es_demo === true,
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
      .select("id, rol, texto_anonimizado")
      .eq("sesion_id", sesionId)
      .order("creado", { ascending: false })
      .limit(19);
    if (errorPrevios) console.error("chat historial", errorPrevios.code);
    const ultimo = validado.messages.at(-1)!;
    const guardados = previos ?? [];
    const ultimoUsuario = guardados.find((fila) => fila.rol === "user");
    const reutiliza = Boolean(validado.turnoId && ultimoUsuario?.id === validado.turnoId);
    if ((validado.regenerar || validado.turnoId) && !reutiliza) {
      return new Response("No hay una respuesta que regenerar", { status: 400 });
    }
    const historial: MensajeValido[] = armarHistorial(guardados, ultimo.content, reutiliza);

    const { data: reservado, error: errorReserva } = await supabase.rpc("reservar_uso");
    if (errorReserva) {
      console.error("chat cupo", errorReserva.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }
    if (reservado !== true) return new Response("Llegaste al máximo de mensajes de esta hora", { status: 429 });

    const { data: prueba, error: errorPrueba } = await supabase.rpc("leer_prueba", { p_sesion: sesionId });
    if (errorPrueba) {
      console.error("chat leer_prueba", errorPrueba.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }

    const cabecerasExtra: Record<string, string> = {};
    if (!reutiliza) {
      const usuario = await escritura.from("turnos").insert({
        sesion_id: sesionId,
        rol: "user",
        texto_anonimizado: anonimizar(ultimo.content),
      }).select("id").maybeSingle();
      if (usuario.error) console.error("chat turno alumno", usuario.error.code);
      if (usuario.data?.id) cabecerasExtra["x-turno-id"] = usuario.data.id;
    }
    const entregar = usarServidor() ? responderServidor : responder;
    return cupo.retener(await entregar(historial, req.signal, sesionId, reutiliza ? null : estadoDe(prueba), cabecerasExtra, async (respuesta) => {
      const fila = {
        sesion_id: sesionId,
        rol: "assistant",
        texto_anonimizado: anonimizar(respuesta.texto ?? ""),
        paginas_recuperadas: respuesta.pasajes ?? [],
        latencia_ms: respuesta.latencia_ms ?? null,
      };
      let asistente = await escritura.from("turnos").insert({ ...fila, politica: respuesta.politica ?? null });
      if (asistente.error && COLUMNA_FALTANTE.has(asistente.error.code)) {
        asistente = await escritura.from("turnos").insert(fila);
      }
      if (asistente.error) console.error("chat turno pluma", asistente.error.code);
      if (!reutiliza && respuesta.prueba != null) {
        const estado = respuesta.prueba;
        const guardada = servicio && typeof estado === "object" && !Array.isArray(estado)
          ? await servicio.rpc("guardar_prueba_servidor", {
            p_sesion: sesionId,
            p_usuario: user.id,
            p_estado: anonimizarDatos(estado) as Json,
            p_version: versionDe(prueba) ?? undefined,
          })
          : null;
        if (!guardada || guardada.error) {
          console.error("chat guardar_prueba", guardada?.error?.code ?? "servicio o estado inválidos");
          respuesta.texto = `${respuesta.texto ?? ""}\n\nNo pude guardar el avance de la prueba.`;
        }
      }
    }));
  } finally {
    cupo.soltarSiLibre();
  }
}

async function responder(
  messages: MensajeValido[],
  signal: AbortSignal,
  sesionId: string,
  prueba: unknown,
  cabecerasExtra: Record<string, string>,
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
  return emitir(data.texto ?? texto, sesionId, cabecerasExtra);
}

async function responderServidor(
  messages: MensajeValido[],
  signal: AbortSignal,
  sesionId: string,
  prueba: unknown,
  cabecerasExtra: Record<string, string>,
  guardar: (respuesta: Respuesta) => Promise<void>,
) {
  let flujo: Awaited<ReturnType<typeof abrirFlujo>>;
  try {
    flujo = await abrirFlujo(JSON.stringify({ messages, prueba: prueba ?? null }), signal);
  } catch {
    if (signal.aborted) return new Response(null, { status: 499 });
    console.error("chat servidor");
    return new Response(mensajeAlumno(null), { status: 500 });
  }
  if (signal.aborted) return new Response(null, { status: 499 });
  const stream = new ReadableStream({
    async start(controller) {
      const lector = flujo.cuerpo.getReader();
      const decoder = new TextDecoder();
      let recibido = "";
      try {
        while (!signal.aborted) {
          const { done, value } = await lector.read();
          if (done) break;
          recibido += decoder.decode(value, { stream: true });
          controller.enqueue(value);
        }
        const data = await flujo.fin;
        if (data.fin_modelo && data.fin_modelo !== "STOP") console.error("chat fin del modelo", data.fin_modelo);
        if (!signal.aborted && (data.texto ?? "").trim()) await guardar(data);
        // Tras un reemplazo, lo que ve el alumno es solo lo que sigue al separador.
        const extra = (data.texto ?? "").slice(trasReemplazo(recibido).length);
        if (extra) controller.enqueue(new TextEncoder().encode(extra));
        controller.close();
      } catch {
        console.error("chat flujo");
        controller.error("corte");
      }
    },
  });
  return new Response(stream, { headers: { ...textHeaders, "x-sesion-id": sesionId, ...cabecerasExtra } });
}

function emitir(texto: string, sesionId: string, cabecerasExtra: Record<string, string>) {
  const encoder = new TextEncoder();
  return new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(encoder.encode(texto));
      controller.close();
    },
  }), { headers: { ...textHeaders, "x-sesion-id": sesionId, ...cabecerasExtra } });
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
