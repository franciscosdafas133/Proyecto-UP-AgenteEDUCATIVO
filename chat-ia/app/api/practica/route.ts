import { respuestaApagada } from "@/lib/apagado";
import { anonimizar, anonimizarEstado } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { conTurno, OCUPADA } from "@/lib/cupo";
import { reservarRuta } from "@/lib/cupo-ruta";
import curso from "@/lib/curso.json";
import {
  bancoEnPausa,
  cupoPractica,
  esRespuestaMotor,
  pausarBanco,
  sinClave,
  validarPractica,
  type PedidoPractica,
  type RespuestaMotor,
} from "@/lib/practica";
import { pedirJSON, usarServidor } from "@/lib/pluma-servicio";
import type { Json } from "@/lib/supabase/database.types";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
export const maxDuration = 120;

// Iniciar puede generar el banco del tema (~50 s) si no hay uno guardado; lo demás tarda 1-3 s.
const PLAZO_INICIAR_MS = 110_000;
const PLAZO_PASO_MS = 20_000;
// Acciones que pueden llamar al modelo: generar el banco y clasificar o juzgar la respuesta.
const CON_MODELO = new Set(["iniciar", "responder", "no_se"]);

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

function incluyeOperacion(estado: Json, operacion: string | undefined) {
  return operacion && estado && typeof estado === "object" && !Array.isArray(estado)
    && Array.isArray(estado.operaciones) && estado.operaciones.includes(operacion);
}

export async function POST(req: Request) {
  // Interruptor de mantenimiento: antes del cuerpo, del cupo, de la concurrencia y del motor.
  const enPausa = respuestaApagada("practica");
  if (enPausa) return enPausa;
  const leido = await leerJsonAcotado(req);
  if (!leido.ok) return json({ error: leido.status === 413 ? DEMASIADO_GRANDE : "Cuerpo inválido" }, leido.status === 413 ? 413 : 400);
  const validado = validarPractica(leido.body);
  if (!validado.ok) return json({ error: "Cuerpo inválido" }, 400);

  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad" }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;

  // El banco trae la clave: solo el servidor lo lee y lo escribe.
  const servicio = crearServicio();
  if (!servicio || !usarServidor()) return json({ error: "La práctica no está disponible en este momento." }, 503);
  return conTurno(req, cupoPractica.pedir(user.id, req.signal)!,
    () => atender(req, supabase, servicio, user, validado.pedido), { ocupada: () => json({ error: OCUPADA }, 429) });
}

async function atender(
  req: Request,
  supabase: Awaited<ReturnType<typeof createClient>>,
  servicio: NonNullable<ReturnType<typeof crearServicio>>,
  user: { id: string },
  { accion, tema, practicaId, texto, opcion, version, operacion }: PedidoPractica,
): Promise<Response> {
  // El tope por hora se descuenta al entrar: esperar en la cola no gasta un paso.
  if (CON_MODELO.has(accion)) {
    const reserva = await reservarRuta(supabase, "practica");
    if (!reserva.ok) return json({ error: reserva.error }, reserva.status);
  }

  const inicio = Date.now();
  try {
    const temaMotor = { id: tema.id, nombre: tema.nombre, desde: tema.desde, hasta: tema.hasta };

    if (accion === "iniciar") {
      const { data: perfil } = await supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle();
      const { data: fila, error: errorCurso } = await supabase.from("cursos").select("id").limit(1).maybeSingle();
      if (errorCurso || !fila) return json({ error: "No hay curso configurado" }, 500);
      // Banco ya guardado para este tema (el más reciente). Python prefiere el archivo revisado si existe.
      const { data: guardado } = await servicio
        .from("practica_bancos")
        .select("contenido, origen")
        .eq("curso_id", fila.id)
        .eq("tema", tema.id)
        .order("creado", { ascending: false })
        .limit(1)
        .maybeSingle();
      // Una práctica nueva alterna la variante: la segunda empieza cada caso por su comprobación (TASK-61).
      const { count: previas } = await servicio
        .from("practicas")
        .select("id", { count: "exact", head: true })
        .eq("user_id", user.id)
        .eq("tema", tema.id);
      // Sin banco guardado el motor lo genera; tras un fallo reciente no se vuelve a pagar.
      const generaBanco = !guardado?.contenido;
      if (generaBanco && bancoEnPausa(tema.id)) {
        return json({ error: "No pude armar la práctica de este tema hace un momento. Prueba con otro tema o vuelve en unos minutos." }, 503);
      }
      let motor: RespuestaMotor;
      try {
        motor = await llamar(
          {
            accion, curso: curso.id, tema: temaMotor, banco: guardado?.contenido ?? null, origen: guardado?.origen ?? null,
            variante: (previas ?? 0) % 2,
          },
          req.signal,
          PLAZO_INICIAR_MS,
        );
      } catch (fallo) {
        if (generaBanco && !req.signal.aborted) pausarBanco(tema.id);
        throw fallo;
      }
      if (!motor.ok) {
        if (generaBanco) pausarBanco(tema.id);
        return json({ error: "No pude armar la práctica con el material de este tema. Prueba con otro tema." }, 422);
      }
      const { data: banco, error: errorBanco } = await servicio
        .from("practica_bancos")
        .upsert(
          { curso_id: fila.id, tema: tema.id, huella: motor.huella!, contenido: motor.banco as Json, origen: motor.origen ?? "generado" },
          { onConflict: "curso_id,tema,huella", ignoreDuplicates: false },
        )
        .select("id")
        .single();
      if (errorBanco || !banco) {
        console.error("practica banco", errorBanco?.code);
        return json({ error: "No se pudo guardar la práctica" }, 500);
      }
      const { data: nueva, error: errorNueva } = await servicio
        .from("practicas")
        .insert({
          user_id: user.id,
          curso_id: fila.id,
          tema: tema.id,
          banco_id: banco.id,
          estado: motor.estado as Json,
          de_docente: perfil?.rol === "docente",
          de_demo: perfil?.es_demo === true,
        })
        .select("id, version")
        .single();
      if (errorNueva || !nueva) {
        console.error("practica nueva", errorNueva?.code);
        return json({ error: "No se pudo guardar la práctica" }, 500);
      }
      await registrar(servicio, nueva.id, motor, "", Date.now() - inicio);
      return json({ practicaId: nueva.id, version: nueva.version, vista: sinClave(motor.vista!) });
    }

    const consulta = servicio
      .from("practicas")
      .select("id, estado, version, banco_id")
      .eq("user_id", user.id)
      .eq("tema", tema.id);
    const { data: practica, error: errorPractica } = await (practicaId
      ? consulta.eq("id", practicaId)
      : consulta.eq("terminado", false).order("actualizado", { ascending: false }).limit(1)).maybeSingle();
    if (errorPractica) return json({ error: "No pude cargar tu práctica." }, 502);
    if (!practica) return !practicaId && accion === "abrir"
      ? json({ practicaId: null }) : json({ error: "No encontré esa práctica" }, 404);
    const conflicto = () => json({ error: "La práctica cambió en otra pestaña. Vuelve a abrirla para seguir." }, 409);
    if (accion !== "abrir" && version !== practica.version && !incluyeOperacion(practica.estado, operacion)) return conflicto();
    const { data: banco } = await servicio.from("practica_bancos").select("contenido").eq("id", practica.banco_id).single();
    if (!banco) return json({ error: "No encontré esa práctica" }, 404);

    const contexto = { curso: curso.id, tema: temaMotor, banco: banco.contenido };
    const motor = await llamar({ ...contexto, accion, estado: practica.estado, texto, opcion, operacion }, req.signal, PLAZO_PASO_MS);
    if (!motor.ok) return json({ error: "No pude seguir la práctica. Inténtalo otra vez." }, 500);
    if (!motor.evento) return json({ practicaId: practica.id, version: practica.version, vista: sinClave(motor.vista!) });
    const terminado = motor.vista?.fase === "fin";
    const { data: guardada, error: errorGuardar } = await servicio
      .from("practicas")
      .update({ estado: anonimizarEstado(motor.estado) as Json, version: practica.version + 1, terminado, actualizado: new Date().toISOString() })
      .eq("id", practica.id)
      .eq("user_id", user.id)
      .eq("version", practica.version)
      .select("id");
    if (errorGuardar) {
      console.error("practica guardar", errorGuardar.code);
      return json({ error: "No se pudo guardar tu avance" }, 500);
    }
    if (!guardada?.length) {
      const { data: actual } = await servicio.from("practicas").select("estado, version")
        .eq("id", practica.id).eq("user_id", user.id).maybeSingle();
      if (!actual || !incluyeOperacion(actual.estado, operacion)) return conflicto();
      const abierta = await llamar({ ...contexto, accion: "abrir", estado: actual.estado }, req.signal, PLAZO_PASO_MS);
      if (!abierta.vista) return conflicto();
      return json({ practicaId: practica.id, version: actual.version, vista: sinClave(abierta.vista) });
    }
    await registrar(servicio, practica.id, motor, accion === "responder" ? texto : "", Date.now() - inicio);
    return json({ practicaId: practica.id, version: practica.version + 1, vista: sinClave(motor.vista!) });
  } catch (err) {
    if (req.signal.aborted) return json({ error: "Cancelado" }, 499);
    console.error("practica", err instanceof Error ? err.message : "error");
    return json({ error: "EDÜKA no pudo responder. Inténtalo otra vez." }, 502);
  }
}

async function llamar(cuerpo: Record<string, unknown>, signal: AbortSignal, plazo: number): Promise<RespuestaMotor> {
  const respuesta = await pedirJSON("/v1/socratico", cuerpo, signal, plazo);
  if (!esRespuestaMotor(respuesta)) throw new Error("motor");
  return respuesta;
}

async function registrar(
  servicio: NonNullable<ReturnType<typeof crearServicio>>,
  practicaId: string,
  motor: RespuestaMotor,
  texto: string,
  ms: number,
) {
  const evento = motor.evento;
  if (!evento) return;
  const { error } = await servicio.from("practica_eventos").insert({
    practica_id: practicaId,
    fase: evento.fase,
    caso: evento.caso,
    accion: evento.accion,
    rama: evento.rama,
    nivel: Math.max(0, Math.min(4, evento.nivel ?? 0)),
    resultado: evento.resultado,
    revelo: evento.revelo === true,
    clasificador: evento.clasificador,
    texto_anonimizado: texto ? anonimizar(texto) : null,
    ms,
  });
  if (error) console.error("practica evento", error.code);
}
