import { exigirAviso } from "@/lib/aviso";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { faltantes, sinResponder, validarEncuesta, validarRespuestas } from "@/lib/prueba-entrada";
import { leerVista, pedidoPrueba, resultadoCodigo, resultadoGuardar } from "@/lib/prueba-entrada-servidor";
import type { Json } from "@/lib/supabase/database.types";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
// Doce textos y el párrafo al máximo (ver prueba-entrada.ts), con tildes y escapes, caben en 160 KB.
const MAX_CUERPO = 160 * 1024;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

type Servicio = NonNullable<ReturnType<typeof crearServicio>>;

// Sesión, aviso y servicio, en el mismo orden que las demás rutas. Ninguna respuesta va al registro: solo códigos.
async function abrir(): Promise<Response | { usuario: string; servicio: Servicio }> {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;
  const servicio = crearServicio();
  if (!servicio) return json({ error: "La prueba no está disponible." }, 503);
  return { usuario: user.id, servicio };
}

function fallo(donde: string, codigo?: string) {
  console.error("prueba", donde, codigo ?? "respuesta inesperada");
  return json({ error: "No pudimos conectar con tu prueba. Inténtalo otra vez." }, 502);
}

export async function GET() {
  const acceso = await abrir();
  if (acceso instanceof Response) return acceso;
  const { data, error } = await acceso.servicio.rpc("prueba_estado", { p_usuario: acceso.usuario });
  const vista = error ? null : leerVista(data);
  return vista ? json(vista) : fallo("estado", error?.code);
}

export async function POST(req: Request) {
  const leido = await leerJsonAcotado(req, MAX_CUERPO);
  if (!leido.ok && leido.status === 413) return json({ error: DEMASIADO_GRANDE }, 413);
  const pedido = pedidoPrueba.safeParse(leido.ok ? leido.body : null);
  if (!pedido.success) return json({ error: "No pude leer ese pedido." }, 400);
  const entrada = pedido.data;
  const acceso = await abrir();
  if (acceso instanceof Response) return acceso;
  const { usuario, servicio } = acceso;

  if (entrada.accion === "entrar") {
    const { data, error } = await servicio.rpc("prueba_entrar", { p_usuario: usuario, p_codigo: entrada.codigo });
    if (error) return fallo("entrar", error.code);
    const rechazo = resultadoCodigo.safeParse(data);
    if (rechazo.success && rechazo.data.estado === "espera") {
      const minutos = Math.ceil(rechazo.data.segundos / 60);
      return json({ error: `Probaste muchos códigos. Espera ${minutos} min y vuelve a intentarlo.` }, 429);
    }
    if (rechazo.success) return json({ error: "Ese código no es. Revísalo con tu docente." }, 422);
    const vista = leerVista(data);
    return vista ? json(vista) : fallo("entrar");
  }

  // Las respuestas se comparan con las preguntas de la forma que le tocó, no con lo que diga el navegador.
  const actual = await servicio.rpc("prueba_estado", { p_usuario: usuario, p_id: entrada.id });
  const vista = actual.error ? null : leerVista(actual.data);
  if (!vista) return fallo("estado", actual.error?.code);
  const { parte } = entrada;
  // Una pestaña que quedó atrás: esa parte ya se entregó y no cambia más.
  if (vista.estado === "terminada" || (parte === "prueba" && vista.estado === "encuesta")) {
    return json({ estado: "entregada" });
  }
  const entregar = entrada.accion === "entregar";
  let respuestas;
  let faltan: string[] = [];
  if (parte === "prueba" && vista.estado === "en_curso") {
    respuestas = validarRespuestas(vista.forma, entrada.respuestas);
    if (respuestas) faltan = faltantes(vista.forma, respuestas);
  } else if (parte === "encuesta" && vista.estado === "encuesta") {
    respuestas = validarEncuesta(vista.encuesta, entrada.respuestas);
    if (respuestas) faltan = sinResponder(vista.encuesta, respuestas);
  } else {
    return json({ error: "No encontramos tu prueba." }, 404);
  }
  if (!respuestas) return json({ error: "Esas respuestas no son de tu prueba." }, 400);
  // Lo que se va guardando sí puede estar incompleto.
  if (entregar && faltan.length > 0) return json({ estado: "faltan", faltan, error: "Todavía falta responder algo." }, 422);

  const { data, error } = await servicio.rpc("prueba_guardar", {
    p_usuario: usuario, p_id: entrada.id, p_parte: parte, p_version: entrada.version, p_editor: entrada.editor, p_paso: entrada.paso,
    p_respuestas: respuestas as Json, p_posicion: entrada.posicion, p_entregar: entregar,
  });
  const resultado = error ? null : resultadoGuardar.safeParse(data).data;
  if (!resultado) return fallo("guardar", error?.code);
  if (resultado.estado === "sin_prueba") return json({ error: "No encontramos tu prueba." }, 404);
  return json(resultado, resultado.estado === "atrasado" || resultado.estado === "conflicto" ? 409 : 200);
}
