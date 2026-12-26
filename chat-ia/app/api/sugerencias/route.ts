import { createHash } from "node:crypto";
import { exigirAviso } from "@/lib/aviso";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { reservarRuta } from "@/lib/cupo-ruta";
import { anonimizarSugerencia, pedidoSugerencia, tienePreguntaEnQuiz } from "@/lib/sugerencias";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
const MAX_CUERPO_SUGERENCIA = 8 * 1024;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

// Misma respuesta si la referencia no existe o pertenece a otra persona: no revela cuál es el caso.
function referenciaInvalida(cual: "el mensaje" | "el quiz" | "la práctica") {
  return json(
    { error: `No se pudo verificar ${cual}. Puedes enviar tu sugerencia sin esa referencia.`, sinReferencia: true },
    403,
  );
}

export async function POST(req: Request) {
  const leido = await leerJsonAcotado(req, MAX_CUERPO_SUGERENCIA);
  if (!leido.ok) {
    return json({ error: leido.status === 413 ? DEMASIADO_GRANDE : "No pude leer tu sugerencia." }, leido.status === 413 ? 413 : 400);
  }
  const validado = pedidoSugerencia.safeParse(leido.body);
  if (!validado.success) {
    const detalle = validado.error.issues[0]?.message;
    const mensaje = detalle && (detalle.includes("sugerencia") || detalle.includes("pregunta"))
      ? detalle
      : "No pude leer tu sugerencia.";
    return json({ error: mensaje }, 400);
  }
  const entrada = validado.data;

  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);

  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;

  const servicio = crearServicio();
  if (!servicio) return json({ error: "Las sugerencias no están disponibles en este momento." }, 503);

  // Tope de 10 por hora antes de consultar referencias para impedir tanteos de identificadores.
  const reserva = await reservarRuta(supabase, "sugerencia");
  if (!reserva.ok) return json({ error: reserva.error }, reserva.status);

  if (entrada.turnoId) {
    const { data: turno, error: errorTurno } = await servicio
      .from("turnos")
      .select("sesion_id")
      .eq("id", entrada.turnoId)
      .maybeSingle();
    if (errorTurno) {
      console.error("sugerencias turno", errorTurno.code);
      return json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, 502);
    }
    if (!turno) return referenciaInvalida("el mensaje");
    const { data: sesion, error: errorSesion } = await servicio
      .from("sesiones")
      .select("id")
      .eq("id", turno.sesion_id)
      .eq("user_id", user.id)
      .maybeSingle();
    if (errorSesion) {
      console.error("sugerencias sesion", errorSesion.code);
      return json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, 502);
    }
    if (!sesion) return referenciaInvalida("el mensaje");
  }

  if (entrada.quizId) {
    const { data: quiz, error: errorQuiz } = await servicio
      .from("quiz_intentos")
      .select("id, estado")
      .eq("id", entrada.quizId)
      .eq("user_id", user.id)
      .maybeSingle();
    if (errorQuiz) {
      console.error("sugerencias quiz", errorQuiz.code);
      return json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, 502);
    }
    if (!quiz) return referenciaInvalida("el quiz");
    if (entrada.preguntaId && !tienePreguntaEnQuiz(quiz.estado, entrada.preguntaId)) {
      return json({ error: "Esa pregunta no corresponde a este quiz." }, 400);
    }
  }

  if (entrada.practicaId) {
    const { data: practica, error: errorPractica } = await servicio
      .from("practicas")
      .select("id")
      .eq("id", entrada.practicaId)
      .eq("user_id", user.id)
      .maybeSingle();
    if (errorPractica) {
      console.error("sugerencias practica", errorPractica.code);
      return json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, 502);
    }
    if (!practica) return referenciaInvalida("la práctica");
  }

  const { data: perfil } = await servicio
    .from("perfiles")
    .select("rol, es_demo")
    .eq("user_id", user.id)
    .maybeSingle();

  const solicitudClave = entrada.solicitudId
    ? createHash("sha256").update(`${user.id}:${entrada.solicitudId}`).digest("hex")
    : null;

  const { error } = await servicio.from("sugerencias").insert({
    user_id: user.id,
    pantalla: entrada.pantalla,
    texto: anonimizarSugerencia(entrada.texto),
    turno_id: entrada.turnoId ?? null,
    quiz_id: entrada.quizId ?? null,
    pregunta_id: entrada.preguntaId ?? null,
    practica_id: entrada.practicaId ?? null,
    tema: entrada.tema ?? null,
    solicitud_clave: solicitudClave,
    de_demo: perfil?.es_demo === true || perfil?.rol === "docente",
  });

  if (error) {
    if (error.code === "23505" && entrada.solicitudId) return json({ ok: true });
    console.error("sugerencias guardar", error.code);
    return json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, 502);
  }

  return json({ ok: true });
}
