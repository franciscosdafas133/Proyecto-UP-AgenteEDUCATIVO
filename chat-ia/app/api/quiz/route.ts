import { anonimizarDatos } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import { pedirJSON, usarServidor } from "@/lib/pluma-servicio";
import { soltarCupoPractica, tomarCupoPractica } from "@/lib/practica";
import { aceptaRespuestas, armado, corregido, estadoQuiz, limpiarRespuestas, pedidoQuiz, vistaQuiz } from "@/lib/quiz-practico";
import type { Json } from "@/lib/supabase/database.types";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";
import { temaPorId } from "@/lib/temas";

export const runtime = "nodejs";
export const maxDuration = 120;
const plazo = 110_000;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

export async function GET() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const servicio = crearServicio();
  if (!servicio) return json({ error: "El quiz no está disponible." }, 503);
  const { data, error } = await servicio.from("quiz_intentos").select("id, titulo, terminado, actualizado")
    .eq("user_id", user.id).order("actualizado", { ascending: false }).limit(15);
  if (error) return json({ error: "No se pudieron cargar tus quizzes." }, 502);
  return json({ intentos: data });
}

export async function POST(req: Request) {
  const pedido = pedidoQuiz.safeParse(await req.json().catch(() => null));
  if (!pedido.success) return json({ error: "No pude leer ese pedido." }, 400);
  const entrada = pedido.data;
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;
  const servicio = crearServicio();
  if (!servicio) return json({ error: "El quiz no está disponible." }, 503);

  try {
    if (entrada.accion === "armar") {
      if (!usarServidor()) return json({ error: "El quiz no está disponible." }, 503);
      const temas = [...new Set(entrada.temas)];
      if (temas.some((id) => id === "lecturas" || id === "sin-tema" || !temaPorId(id))) {
        return json({ error: "Elige temas del quiz. Puedes trabajar Lecturas en la práctica paso a paso." }, 400);
      }
      const [{ data: curso, error: errorCurso }, { data: perfil, error: errorPerfil }, { data: previos, error: errorPrevios }] = await Promise.all([
        supabase.from("cursos").select("id").limit(1).maybeSingle(),
        supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle(),
        servicio.from("quiz_intentos").select("estado").eq("user_id", user.id)
          .order("actualizado", { ascending: false }).limit(8),
      ]);
      if (errorCurso || errorPerfil || errorPrevios || !curso) return json({ error: "No pude abrir el quiz." }, 502);
      if (!tomarCupoPractica()) return json({ error: "Pluma está ocupada. Intenta en unos segundos." }, 429);
      let motor: unknown;
      try {
        const anteriores = previos?.flatMap((p) => {
          const estado = estadoQuiz.safeParse(p.estado);
          return estado.success ? estado.data.vistas.map((i) => i.id) : [];
        }) ?? [];
        motor = await pedirJSON("/v1/quiz", { ...entrada, temas, anteriores }, req.signal, plazo);
      } finally {
        soltarCupoPractica();
      }
      const datos = armado.safeParse(motor);
      if (!datos.success) {
        const aviso = motor && typeof motor === "object" && "error" in motor && typeof motor.error === "string"
          ? motor.error : "No pude armar un quiz con ejercicios comprobados.";
        return json({ error: aviso }, 422);
      }
      const estado = { ...datos.data, respuestas: {}, posicion: 0, restante: null, finaliza: null, resultados: null, entregado: false };
      const titulo = entrada.modo === "temas"
        ? `Quiz de ${estado.secciones.map((s) => s.titulo).join(", ")}`
        : `Simulacro de ${entrada.modo}`;
      const { data: intento, error } = await servicio.from("quiz_intentos").insert({
        user_id: user.id, curso_id: curso.id, titulo, estado: estado as Json,
        de_prueba: perfil?.rol === "docente" || perfil?.es_demo === true,
      }).select("id, version").single();
      if (error || !intento) return json({ error: "No pude guardar el quiz." }, 502);
      return json(vistaQuiz(intento.id, titulo, intento.version, estado));
    }

    const { data: intento, error } = await servicio.from("quiz_intentos").select("id, titulo, estado, version")
      .eq("id", entrada.id).eq("user_id", user.id).maybeSingle();
    if (error) return json({ error: "No pude cargar este quiz." }, 502);
    if (!intento) return json({ error: "No encontré ese quiz." }, 404);
    const parseado = estadoQuiz.safeParse(intento.estado);
    if (!parseado.success) return json({ error: "No pude leer el avance del quiz." }, 502);
    const estado = parseado.data;
    if (estado.resultados || entrada.accion === "abrir") {
      return json(vistaQuiz(intento.id, intento.titulo, intento.version, estado));
    }

    const ahora = Date.now();
    const vencido = estado.finaliza !== null && estado.finaliza <= ahora;
    let versionBase = intento.version;
    if (entrada.accion === "reloj") {
      if (estado.restante !== null || !estado.tiempos.includes(entrada.minutos)) {
        return json({ error: "Ese tiempo ya se eligió o no está disponible." }, 409);
      }
      estado.restante = entrada.minutos * 60_000;
      estado.finaliza = ahora + estado.restante;
    } else if (entrada.accion === "reanudar") {
      if (!estado.restante || estado.finaliza !== null) return json({ error: "El quiz no está en pausa." }, 409);
      estado.finaliza = ahora + estado.restante;
    } else {
      const reintento = estado.entregado && entrada.accion === "entregar";
      if (!reintento && entrada.version !== versionBase) {
        return json({ error: "Este quiz cambió en otra pestaña. Ábrelo de nuevo." }, 409);
      }
      if (estado.finaliza === null && !reintento) return json({ error: "Inicia el reloj para responder." }, 409);
      if (aceptaRespuestas(estado, ahora)) {
        estado.respuestas = limpiarRespuestas(estado, entrada.respuestas);
        estado.posicion = Math.min(entrada.posicion, estado.vistas.length - 1);
      }
      if (entrada.accion === "entregar" || vencido) {
        if (!usarServidor()) return json({ error: "La corrección no está disponible." }, 503);
        if (!tomarCupoPractica()) return json({ error: "Pluma está ocupada. Intenta en unos segundos." }, 429);
        try {
          if (!estado.entregado) {
            estado.entregado = true;
            estado.finaliza = null;
            const { data: recibida, error: errorEntrega } = await servicio.from("quiz_intentos").update({
              estado: { ...estado, respuestas: anonimizarDatos(estado.respuestas) } as Json,
              version: versionBase + 1,
              actualizado: new Date().toISOString(),
            }).eq("id", intento.id).eq("user_id", user.id).eq("version", versionBase).select("id").maybeSingle();
            if (errorEntrega) return json({ error: "No pude guardar la entrega." }, 502);
            if (!recibida) return json({ error: "El quiz cambió en otra pestaña. Ábrelo de nuevo." }, 409);
            versionBase += 1;
          }
          const motor = corregido.safeParse(await pedirJSON("/v1/quiz", {
            accion: "corregir", secciones: estado.secciones, respuestas: estado.respuestas,
          }, req.signal, plazo));
          if (!motor.success) return json({ error: "No pude terminar la corrección. Puedes reintentar." }, 502);
          estado.resultados = motor.data.resultados;
          estado.finaliza = null;
        } finally {
          soltarCupoPractica();
        }
      } else if (entrada.accion === "pausar" && estado.finaliza !== null) {
        estado.restante = estado.finaliza - ahora;
        estado.finaliza = null;
      }
    }
    const persistido = { ...estado, respuestas: anonimizarDatos(estado.respuestas), resultados: anonimizarDatos(estado.resultados) };
    const version = versionBase + 1;
    const { data: guardado, error: errorGuardar } = await servicio.from("quiz_intentos").update({
      estado: persistido as Json, version, actualizado: new Date().toISOString(), terminado: Boolean(estado.resultados),
    }).eq("id", intento.id).eq("user_id", user.id).eq("version", versionBase).select("id").maybeSingle();
    if (errorGuardar) return json({ error: "No pude guardar el avance del quiz." }, 502);
    if (!guardado) return json({ error: "Este quiz cambió en otra pestaña. Ábrelo de nuevo." }, 409);
    return json(vistaQuiz(intento.id, intento.titulo, version, estado));
  } catch {
    if (req.signal.aborted) return json({ error: "Solicitud cancelada." }, 499);
    return json({ error: "Pluma no pudo completar el pedido. Puedes reintentar." }, 502);
  }
}
