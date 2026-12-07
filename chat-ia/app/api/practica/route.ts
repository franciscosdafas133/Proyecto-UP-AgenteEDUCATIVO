import { anonimizar, anonimizarDatos } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import curso from "@/lib/curso.json";
import {
  esRespuestaMotor,
  sinClave,
  soltarCupoPractica,
  tomarCupoPractica,
  validarPractica,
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

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return json({ error: "Cuerpo inválido" }, 400);
  }
  const validado = validarPractica(body);
  if (!validado.ok) return json({ error: "Cuerpo inválido" }, 400);
  const { accion, tema, practicaId, texto, opcion } = validado.pedido;

  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad" }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;

  // El banco trae la clave: solo el servidor lo lee y lo escribe.
  const servicio = crearServicio();
  if (!servicio || !usarServidor()) return json({ error: "La práctica no está disponible en este momento." }, 503);
  if (!tomarCupoPractica()) return json({ error: "Pluma está ocupada, intenta en unos segundos" }, 429);

  const inicio = Date.now();
  try {
    const { data: perfil } = await supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle();
    const { data: fila, error: errorCurso } = await supabase.from("cursos").select("id").limit(1).maybeSingle();
    if (errorCurso || !fila) return json({ error: "No hay curso configurado" }, 500);
    const temaMotor = { id: tema.id, nombre: tema.nombre, desde: tema.desde, hasta: tema.hasta };

    if (accion === "iniciar") {
      // Banco ya guardado para este tema (el más reciente). Python prefiere el archivo revisado si existe.
      const { data: guardado } = await servicio
        .from("practica_bancos")
        .select("contenido, origen")
        .eq("curso_id", fila.id)
        .eq("tema", tema.id)
        .order("creado", { ascending: false })
        .limit(1)
        .maybeSingle();
      const motor = await llamar(
        { accion, curso: curso.id, tema: temaMotor, banco: guardado?.contenido ?? null, origen: guardado?.origen ?? null },
        req.signal,
        PLAZO_INICIAR_MS,
      );
      if (!motor.ok) {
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
        .select("id")
        .single();
      if (errorNueva || !nueva) {
        console.error("practica nueva", errorNueva?.code);
        return json({ error: "No se pudo guardar la práctica" }, 500);
      }
      await registrar(servicio, nueva.id, motor, "", Date.now() - inicio);
      return json({ practicaId: nueva.id, vista: sinClave(motor.vista!) });
    }

    const { data: practica, error: errorPractica } = await servicio
      .from("practicas")
      .select("id, estado, version, terminado, banco_id, tema")
      .eq("id", practicaId!)
      .eq("user_id", user.id)
      .maybeSingle();
    if (errorPractica || !practica || practica.tema !== tema.id) return json({ error: "No encontré esa práctica" }, 404);
    const { data: banco } = await servicio.from("practica_bancos").select("contenido").eq("id", practica.banco_id).single();
    if (!banco) return json({ error: "No encontré esa práctica" }, 404);

    const motor = await llamar(
      { accion, curso: curso.id, tema: temaMotor, banco: banco.contenido, estado: practica.estado, texto, opcion },
      req.signal,
      PLAZO_PASO_MS,
    );
    if (!motor.ok) return json({ error: "No pude seguir la práctica. Inténtalo otra vez." }, 500);
    const terminado = motor.vista?.fase === "fin";
    const { data: guardada, error: errorGuardar } = await servicio
      .from("practicas")
      .update({ estado: anonimizarDatos(motor.estado) as Json, version: practica.version + 1, terminado, actualizado: new Date().toISOString() })
      .eq("id", practica.id)
      .eq("version", practica.version)
      .select("id");
    if (errorGuardar) {
      console.error("practica guardar", errorGuardar.code);
      return json({ error: "No se pudo guardar tu avance" }, 500);
    }
    if (!guardada?.length) return json({ error: "La práctica cambió en otra pestaña. Recarga para seguir." }, 409);
    await registrar(servicio, practica.id, motor, accion === "responder" ? texto : "", Date.now() - inicio);
    return json({ practicaId: practica.id, vista: sinClave(motor.vista!) });
  } catch (err) {
    if (req.signal.aborted) return json({ error: "Cancelado" }, 499);
    console.error("practica", err instanceof Error ? err.message : "error");
    return json({ error: "Pluma no pudo responder. Inténtalo otra vez." }, 502);
  } finally {
    soltarCupoPractica();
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
