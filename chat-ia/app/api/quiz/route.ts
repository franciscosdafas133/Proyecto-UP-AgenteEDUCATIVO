import { respuestaApagada } from "@/lib/apagado";
import { anonimizarDatos, SIN_TERCEROS } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import { proximaEvaluacion } from "@/lib/calendario";
import { conTurno, OCUPADA } from "@/lib/cupo";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { reservarRuta } from "@/lib/cupo-ruta";
import { fechaDelTurno, leerFechaPrueba, turnoPrueba } from "@/lib/fecha-prueba";
import { pedirJSON, usarServidor } from "@/lib/pluma-servicio";
import { cupoPractica } from "@/lib/practica";
import { aceptaRespuestas, armado, avisoArmado, corregido, estadoQuiz, GRACIA_ENTREGA_MS, limpiarRespuestas, MAX_PAUSAS, modoDelPedido, pedidoQuiz, TITULO_SIMULACRO, vistaQuiz, type EstadoQuiz, type ResultadoQuiz } from "@/lib/quiz-practico";
import { QUIZ_CAMBIADO } from "@/lib/quiz-en-curso";
import { guardarRespuestas, leerRespuestas } from "@/lib/quiz-respuestas";
import type { Json } from "@/lib/supabase/database.types";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";
import { temaPorId } from "@/lib/temas";

export const runtime = "nodejs";
export const maxDuration = 120;
const plazo = 110_000;
// Las respuestas suman a lo más 100 000 caracteres (ver quiz-practico.ts); con tildes,
// escapes y nombres de campo caben de sobra en 512 KB.
const MAX_CUERPO_QUIZ = 512 * 1024;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

type Servicio = NonNullable<ReturnType<typeof crearServicio>>;

// Arranca la consulta (también si es un builder de Supabase) y evita rechazos sin capturar si luego se descarta.
function adelantar<T>(consulta: PromiseLike<T>): Promise<T> {
  const promesa = Promise.resolve(consulta);
  promesa.catch(() => {});
  return promesa;
}

function subDeToken(token: unknown) {
  if (typeof token !== "string") return undefined;
  const partes = token.split(".");
  if (partes.length !== 3 || !partes[1]) return undefined;
  try {
    const { sub } = JSON.parse(Buffer.from(partes[1], "base64url").toString("utf8"));
    return typeof sub === "string" ? sub || undefined : undefined;
  } catch {
    return undefined;
  }
}

function leerIntento(servicio: Servicio, usuario: string, id: string) {
  return servicio.from("quiz_intentos").select("id, titulo, estado, version, de_prueba")
    .eq("id", id).eq("user_id", usuario).maybeSingle();
}

async function leerEsDemo(supabase: Awaited<ReturnType<typeof createClient>>, userId: string) {
  try {
    const { data, error } = await supabase.from("perfiles").select("es_demo").eq("user_id", userId).maybeSingle();
    return error ? null : data;
  } catch {
    return null;
  }
}

async function persistir(servicio: Servicio, usuario: string, id: string, version: number, estado: EstadoQuiz) {
  const terminado = estado.resultados !== null && estado.resultados.every((r) => !r.pendiente);
  const { data, error } = await servicio.from("quiz_intentos").update({
    estado: estado as Json, version: version + 1, actualizado: new Date().toISOString(), terminado,
  }).eq("id", id).eq("user_id", usuario).eq("version", version).select("id").maybeSingle();
  if (error) return json({ error: "No pude guardar el avance del quiz." }, 502);
  if (!data) return json({ error: QUIZ_CAMBIADO }, 409);
  return null;
}

function cerrar(estado: EstadoQuiz) {
  estado.entregado = true;
  estado.finaliza = null;
}

export async function GET() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const servicio = crearServicio();
  if (!servicio) return json({ error: "El quiz no está disponible." }, 503);
  const conFecha = Boolean(await leerFechaPrueba());
  const [{ data: abiertos, error: errorAbiertos }, perfil] = await Promise.all([
    servicio.from("quiz_intentos").select("id, version, estado")
      .eq("user_id", user.id).eq("terminado", false).order("actualizado", { ascending: false }).limit(15),
    conFecha ? leerEsDemo(supabase, user.id) : null,
  ]);
  if (errorAbiertos) return json({ error: "No se pudieron cargar tus quizzes." }, 502);
  const limite = Date.now() - GRACIA_ENTREGA_MS;
  const estados = new Map<string, EstadoQuiz>();
  const cierres = await Promise.all((abiertos ?? []).map(({ id, version, estado }) => {
    const parseado = estadoQuiz.safeParse(estado);
    if (parseado.success) estados.set(id, parseado.data);
    if (!parseado.success || parseado.data.entregado || parseado.data.resultados || parseado.data.finaliza === null
      || parseado.data.finaliza > limite) return null;
    cerrar(parseado.data);
    return persistir(servicio, user.id, id, version, parseado.data);
  }));
  if (cierres.some((cierre) => cierre?.status === 502)) return json({ error: "No se pudieron actualizar tus quizzes." }, 502);
  const { data, error } = await servicio.from("quiz_intentos").select("id, titulo, terminado, actualizado")
    .eq("user_id", user.id).order("actualizado", { ascending: false }).limit(15);
  if (error) return json({ error: "No se pudieron cargar tus quizzes." }, 502);
  const intentos = data.map((intento) => {
    const estado = estados.get(intento.id);
    return { ...intento,
      entregado: intento.terminado || Boolean(estado?.entregado || estado?.resultados),
      sinEmpezar: !intento.terminado && (estado?.restante ?? null) === null,
    };
  });
  return json({ intentos, proxima: proximaEvaluacion(await fechaDelTurno(perfil))?.id ?? null });
}

export async function POST(req: Request) {
  // Interruptor de mantenimiento: antes del cuerpo, del cupo, de la concurrencia y del motor.
  const enPausa = respuestaApagada("quiz");
  if (enPausa) return enPausa;
  const leido = await leerJsonAcotado(req, MAX_CUERPO_QUIZ);
  if (!leido.ok && leido.status === 413) return json({ error: DEMASIADO_GRANDE }, 413);
  const pedido = pedidoQuiz.safeParse(leido.ok ? leido.body : null);
  if (!pedido.success) return json({ error: "No pude leer ese pedido." }, 400);
  const entrada = pedido.data;
  const supabase = await createClient();
  const salidas = {
    ocupada: () => json({ error: OCUPADA }, 429),
    fallo: () => (req.signal.aborted ? json({ error: "Solicitud cancelada." }, 499)
      : json({ error: "EDÜKA no pudo completar el pedido. Puedes reintentar." }, 502)),
  };

  if (entrada.accion === "armar") {
    const { data: { user } } = await supabase.auth.getUser();
    if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
    const sinAviso = await exigirAviso(supabase, user.id);
    if (sinAviso) return sinAviso;
    const servicio = crearServicio();
    if (!servicio) return json({ error: "El quiz no está disponible." }, 503);
    try {
      if (!usarServidor()) return json({ error: "El quiz no está disponible." }, 503);
      const temas = [...new Set(entrada.temas)];
      if (temas.some((id) => id === "lecturas" || id === "sin-tema" || !temaPorId(id))) {
        return json({ error: "Elige temas del quiz. Puedes trabajar Lecturas en la práctica paso a paso." }, 400);
      }
      // «PC1» escrito en el chat, sin temas marcados, es el mismo simulacro que el de la pantalla.
      const modo = entrada.modo === "temas" && !temas.length ? modoDelPedido(entrada.pedido ?? "") : entrada.modo;
      const [{ data: curso, error: errorCurso }, { data: perfil, error: errorPerfil }, { data: previos, error: errorPrevios }] = await Promise.all([
        supabase.from("cursos").select("id").limit(1).maybeSingle(),
        supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle(),
        servicio.from("quiz_intentos").select("estado").eq("user_id", user.id)
          .order("actualizado", { ascending: false }).limit(8),
      ]);
      if (errorCurso || errorPerfil || errorPrevios || !curso) return json({ error: "No pude abrir el quiz." }, 502);
      return await conTurno(req, cupoPractica.pedir(user.id, req.signal)!, async () => {
        // El tope por hora se descuenta al entrar: esperar en la cola no gasta un quiz.
        const reserva = await reservarRuta(supabase, "quiz");
        if (!reserva.ok) return json({ error: reserva.error }, reserva.status);
        const anteriores = previos?.flatMap((p) => {
          const estado = estadoQuiz.safeParse(p.estado);
          return estado.success ? estado.data.vistas.map((i) => i.id) : [];
        }) ?? [];
        const motor = await pedirJSON("/v1/quiz", {
          ...entrada, modo, temas, anteriores, ...(await turnoPrueba(perfil)),
        }, req.signal, plazo);
        const datos = armado.safeParse(motor);
        if (!datos.success) return json({ error: avisoArmado(motor) }, 422);
        const estado = { ...datos.data, respuestas: {}, posicion: 0, restante: null, finaliza: null, resultados: null, entregado: false, pausas: 0 };
        const titulo = modo === "temas"
          ? `Quiz de ${estado.secciones.map((s) => s.titulo).join(", ")}`
          : TITULO_SIMULACRO[modo];
        const { data: intento, error } = await servicio.from("quiz_intentos").insert({
          user_id: user.id, curso_id: curso.id, titulo, estado: estado as Json,
          de_prueba: perfil?.rol === "docente" || perfil?.es_demo === true,
        }).select("id, version").single();
        if (error || !intento) return json({ error: "No pude guardar el quiz." }, 502);
        return json(vistaQuiz(intento.id, titulo, intento.version, estado));
      }, salidas);
    } catch {
      return salidas.fallo();
    }
  }

  try {
    // Adelanto solo para lanzar las tres lecturas a la vez; la identidad siempre la confirma getUser.
    let adelanto: string | undefined;
    try {
      const sesion = await supabase.auth.getSession();
      if (!sesion?.error) adelanto = subDeToken(sesion?.data?.session?.access_token);
    } catch {}
    const servicio = crearServicio();
    const authP = Promise.resolve(supabase.auth.getUser()).catch(() => null);
    const avisoP = adelanto ? adelantar(exigirAviso(supabase, adelanto)) : null;
    const intentoP = adelanto && servicio ? adelantar(leerIntento(servicio, adelanto, entrada.id)) : null;

    const auth = await authP;
    const user = auth && !auth.error ? auth.data?.user ?? null : null;
    if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);

    const coincide = Boolean(adelanto && user.id === adelanto);
    const sinAviso = coincide && avisoP ? await avisoP : await exigirAviso(supabase, user.id);
    if (sinAviso) return sinAviso;
    if (!servicio) return json({ error: "El quiz no está disponible." }, 503);

    const { data: intento, error } = coincide && intentoP
      ? await intentoP
      : await leerIntento(servicio, user.id, entrada.id);
    if (error) return json({ error: "No pude cargar este quiz." }, 502);
    if (!intento) return json({ error: "No encontré ese quiz." }, 404);
    const parseado = estadoQuiz.safeParse(intento.estado);
    if (!parseado.success) return json({ error: "No pude leer el avance del quiz." }, 502);
    const estado = parseado.data;
    const ahora = Date.now();
    const vencido = estado.finaliza !== null && estado.finaliza <= ahora;
    let versionBase = intento.version;
    const vista = () => json(vistaQuiz(intento.id, intento.titulo, versionBase, {
      ...estado, respuestas: leerRespuestas(intento.id, estado),
    }));

    if (estado.entregado && (entrada.accion !== "entregar" || estado.resultados?.every((r) => !r.pendiente))) {
      return vista();
    }
    // En la gracia, abrir no cierra: la última respuesta todavía puede entrar.
    if (entrada.accion === "abrir" && (!vencido || aceptaRespuestas(estado, ahora))) return vista();

    if ("version" in entrada && entrada.version !== versionBase) {
      return json({ error: QUIZ_CAMBIADO }, 409);
    }

    // El borrador dentro del plazo (incluida la gracia) solo guarda. Pasada la gracia, se cierra
    // con lo ya persistido y no con el texto que llegue tarde.
    const borradorEnPlazo = entrada.accion === "borrador" && aceptaRespuestas(estado, ahora);
    if (!estado.entregado && "respuestas" in entrada && aceptaRespuestas(estado, ahora)
      && (!vencido || entrada.accion === "entregar" || entrada.accion === "borrador")) {
      Object.assign(estado, guardarRespuestas(intento.id, limpiarRespuestas(estado, entrada.respuestas)));
      estado.posicion = Math.min(entrada.posicion, estado.vistas.length - 1);
    }

    if ((vencido || entrada.accion === "entregar") && !borradorEnPlazo) {
      if (!estado.entregado) {
        if (estado.finaliza === null) return json({ error: "Inicia el reloj para responder." }, 409);
        cerrar(estado);
        const errorEntrega = await persistir(servicio, user.id, intento.id, versionBase, estado);
        if (errorEntrega) return errorEntrega;
        versionBase += 1;
      }
      // Sin cupo (de la hora o de la instancia) la corrección queda pendiente: «Entregar» la reintenta.
      if (!usarServidor()) return vista();
      return await conTurno(req, cupoPractica.pedir(user.id, req.signal)!, async () => {
        const [reserva, perfil] = await Promise.all([
          reservarRuta(supabase, "quiz"),
          intento.de_prueba === false ? null : leerEsDemo(supabase, user.id),
        ]);
        if (!reserva.ok) return vista();
        try {
          const motor = corregido.safeParse(await pedirJSON("/v1/quiz", {
            accion: "corregir", secciones: estado.secciones, respuestas: leerRespuestas(intento.id, estado),
            finalizados: estado.resultados?.filter((r) => !r.pendiente) ?? [],
            ...(await turnoPrueba(perfil)),
          }, req.signal, plazo));
          if (!motor.success) return vista();
          estado.resultados = anonimizarDatos(motor.data.resultados, SIN_TERCEROS) as ResultadoQuiz[];
        } catch {
          return vista();
        }
        const errorCorreccion = await persistir(servicio, user.id, intento.id, versionBase, estado);
        if (errorCorreccion) return errorCorreccion;
        versionBase += 1;
        return vista();
      }, { ...salidas, ocupada: vista });
    }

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
      if (estado.finaliza === null) return json({ error: "Inicia el reloj para responder." }, 409);
      if (entrada.accion === "pausar") {
        if (estado.pausas >= MAX_PAUSAS) {
          return json({ error: `Ya usaste las ${MAX_PAUSAS} pausas de este quiz. El tiempo sigue corriendo.` }, 409);
        }
        estado.pausas += 1;
        estado.restante = estado.finaliza - ahora;
        estado.finaliza = null;
      }
    }
    const errorGuardar = await persistir(servicio, user.id, intento.id, versionBase, estado);
    if (errorGuardar) return errorGuardar;
    versionBase += 1;
    return vista();
  } catch {
    return salidas.fallo();
  }
}
