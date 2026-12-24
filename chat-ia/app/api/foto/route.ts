import { createHash, createHmac, randomBytes } from "node:crypto";
import { z } from "zod";
import { respuestaApagada } from "@/lib/apagado";
import { anonimizar } from "@/lib/anonimizar";
import { exigirAviso } from "@/lib/aviso";
import { conTurno, OCUPADA } from "@/lib/cupo";
import { DEMASIADO_GRANDE, leerAcotado, leerJsonAcotado, MAX_CUERPO_JSON } from "@/lib/cuerpo-acotado";
import { reservarRuta } from "@/lib/cupo-ruta";
import { MAX_CONSULTA_FOTO, PEDIR_CONSULTA_FOTO } from "@/lib/consulta-foto";
import { pedirJSON, usarServidor } from "@/lib/pluma-servicio";
import { cupoPractica } from "@/lib/practica";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
export const maxDuration = 120;
const MAX_JPEG = 620_000;
// Una foto lenta no debe retener la ruta: la carga tiene que llegar en este plazo.
const PLAZO_CUERPO_MS = 30_000;

const lectura = z.object({ ok: z.literal(true), legible: z.boolean(), incompleta: z.boolean(), texto: z.string().max(5000) });
const revision = z.object({
  ok: z.literal(true), cumple: z.boolean(), comentario: z.string(),
  errores: z.array(z.object({
    tipo: z.string(), tema: z.string(), fragmento: z.string(), pregunta: z.string(), pagina: z.number(),
  })),
});
const transcripcion = z.object({
  id: z.string().uuid(), token: z.string().regex(/^[\da-f]{48}(?:\.[\da-f]{64})?$/),
  texto: z.string().trim().min(1).max(5000), tema: z.string().max(30).optional(),
});
const confirmacion = z.discriminatedUnion("destino", [
  transcripcion.extend({ destino: z.literal("revision"),
    consulta: z.string({ error: PEDIR_CONSULTA_FOTO }).trim().min(1, PEDIR_CONSULTA_FOTO)
      .max(MAX_CONSULTA_FOTO, "Escribe una consulta de hasta 500 caracteres.") }),
  transcripcion.extend({ destino: z.literal("quiz") }),
]);
const YA_CONFIRMADA = "Ya confirmaste esta transcripción. Carga la página de nuevo para continuar.";

export type RevisionFoto = z.infer<typeof revision>;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

function comprobante(usuario: string, token: string) {
  return createHash("sha256").update(`${usuario}:${token}`).digest("hex");
}

// El comprobante autentica el token entero. La huella permite comparar sin guardar la transcripción.
function huellaLectura(azar: string, texto: string) {
  return createHmac("sha256", azar).update(texto.trim()).digest("hex");
}

async function jpeg(req: Request): Promise<{ ok: true; bytes: Buffer } | { ok: false; status: 400 | 408 | 413 }> {
  const leido = await leerAcotado(req, MAX_JPEG, PLAZO_CUERPO_MS);
  if (!leido.ok) return leido;
  const bytes = leido.bytes;
  if (bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes[2] !== 0xff) return { ok: false, status: 400 };
  return leido;
}

function rechazoCuerpo(status: 400 | 408 | 413, invalido: string) {
  if (status === 413) return json({ error: "La imagen es demasiado grande." }, 413);
  if (status === 408) return json({ error: "La carga tardó demasiado. Vuelve a intentarlo." }, 408);
  return json({ error: invalido }, 400);
}

export async function POST(req: Request) {
  // Interruptor de mantenimiento: antes del cuerpo, del cupo, de la concurrencia y del motor.
  const enPausa = respuestaApagada("foto");
  if (enPausa) return enPausa;
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;
  const servicio = crearServicio();
  if (!servicio || !usarServidor()) return json({ error: "La revisión de fotos no está disponible." }, 503);
  const salidas = {
    ocupada: () => json({ error: OCUPADA }, 429),
    fallo: () => (req.signal.aborted ? json({ error: "Solicitud cancelada." }, 499)
      : json({ error: "No pude completar la revisión. Puedes reintentar." }, 502)),
  };
  try {
    // El cuerpo se lee (con tope y plazo) antes de tomar el cupo compartido con la práctica.
    if (req.headers.get("content-type") === "image/jpeg") {
      const imagen = await jpeg(req);
      if (!imagen.ok) return rechazoCuerpo(imagen.status, "Elige una imagen JPEG o PNG, o un PDF de una página.");
      const [{ data: perfil, error: errorPerfil }, { data: curso, error: errorCurso }] = await Promise.all([
        supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle(),
        supabase.from("cursos").select("id").limit(1).maybeSingle(),
      ]);
      if (errorPerfil || errorCurso || !curso) return json({ error: "No pude abrir la revisión de fotos." }, 502);
      const registro = { user_id: user.id, curso_id: curso.id, de_prueba: perfil?.rol === "docente" || perfil?.es_demo === true };
      return await conTurno(req, cupoPractica.pedir(user.id, req.signal)!, async () => {
        // El tope por hora se descuenta al entrar: esperar en la cola no gasta una foto.
        const reserva = await reservarRuta(supabase, "foto");
        if (!reserva.ok) return json({ error: reserva.error }, reserva.status);
        let motor: z.infer<typeof lectura>;
        try {
          motor = lectura.parse(await pedirJSON("/v1/foto", { accion: "leer", imagen: imagen.bytes.toString("base64") }, req.signal, 90_000));
        } catch (fallo) {
          // El panel cuenta las lecturas fallidas. No hay transcripción que confirmar: el comprobante es solo azar.
          if (!req.signal.aborted) {
            await servicio.from("foto_metricas").insert({
              ...registro, comprobante: comprobante(user.id, randomBytes(24).toString("hex")), estado: "fallo_lectura",
            });
          }
          throw fallo;
        }
        if (motor.incompleta) return json({ incompleta: true });
        const azar = randomBytes(24).toString("hex");
        const token = [azar, huellaLectura(azar, motor.texto)].join(".");
        const { data: foto, error } = await servicio.from("foto_metricas").insert({
          ...registro, comprobante: comprobante(user.id, token), estado: motor.legible ? "pendiente" : "ilegible",
        }).select("id").single();
        if (error || !foto) return json({ error: "No pude registrar la carga." }, 502);
        if (!motor.legible) return json({ legible: false });
        return json({ legible: true, texto: motor.texto, id: foto.id, token });
      }, salidas);
    }

    const leido = await leerJsonAcotado(req, MAX_CUERPO_JSON, PLAZO_CUERPO_MS);
    if (!leido.ok && leido.status !== 400) {
      return json({ error: leido.status === 413 ? DEMASIADO_GRANDE : "La carga tardó demasiado. Vuelve a intentarlo." }, leido.status);
    }
    const entrada = confirmacion.safeParse(leido.ok ? leido.body : null);
    if (!entrada.success) return json({ error: entrada.error.issues.find(({ path }) => path[0] === "consulta")?.message
      ?? "Revisa la transcripción antes de continuar." }, 400);
    const { id, token, texto, tema, destino } = entrada.data;
    const [azar, huella] = token.split(".");
    if (!huella) return json({ error: "Carga la página de nuevo para confirmar la transcripción." }, 409);
    const sello = comprobante(user.id, token);
    const estadoFinal = huellaLectura(azar, texto) === huella ? "primera" : "corregida";
    const { data: foto, error } = await servicio.from("foto_metricas").select("estado")
      .eq("id", id).eq("comprobante", sello).maybeSingle();
    if (error) return json({ error: "No pude cargar la transcripción." }, 502);
    if (!foto || foto.estado === "ilegible") return json({ error: "No encontré esa transcripción." }, 404);
    if (foto.estado !== "pendiente") return json({ error: YA_CONFIRMADA }, 409);

    if (destino === "quiz") {
      const { data: guardada, error: errorGuardar } = await servicio.from("foto_metricas").update({ estado: estadoFinal, errores: [] })
        .eq("id", id).eq("comprobante", sello).eq("estado", "pendiente").select("id").maybeSingle();
      if (errorGuardar) return json({ error: "No pude registrar la confirmación." }, 502);
      if (!guardada) return json({ error: YA_CONFIRMADA }, 409);
      return json({ ok: true });
    }

    const { consulta } = entrada.data;
    return await conTurno(req, cupoPractica.pedir(user.id, req.signal)!, async () => {
      const reserva = await reservarRuta(supabase, "foto");
      if (!reserva.ok) return json({ error: reserva.error }, reserva.status);
      // Reclamo atómico: solo el pedido que pasa la fila de 'pendiente' a 'revisando' paga la revisión.
      const { data: reclamada, error: errorReclamo } = await servicio.from("foto_metricas").update({ estado: "revisando" })
        .eq("id", id).eq("comprobante", sello).eq("estado", "pendiente").select("id").maybeSingle();
      if (errorReclamo) return json({ error: "No pude registrar la confirmación." }, 502);
      if (!reclamada) return json({ error: YA_CONFIRMADA }, 409);
      let resultado: RevisionFoto;
      try {
        // La revisión no compara con la foto: el motor recibe la transcripción sin datos personales.
        resultado = revision.parse(await pedirJSON("/v1/foto", {
          accion: "revisar", texto: anonimizar(texto), tema, consulta: anonimizar(consulta),
        }, req.signal, 110_000));
      } catch (fallo) {
        // Sin revisión, la transcripción vuelve a quedar pendiente para que el alumno pueda reintentar.
        await servicio.from("foto_metricas").update({ estado: "pendiente" })
          .eq("id", id).eq("comprobante", sello).eq("estado", "revisando");
        throw fallo;
      }
      const errores = resultado.errores.map(({ tema, tipo }) => ({ tema, tipo }));
      const { data: guardada, error: errorGuardar } = await servicio.from("foto_metricas").update({ estado: estadoFinal, errores })
        .eq("id", id).eq("comprobante", sello).eq("estado", "revisando").select("id").maybeSingle();
      if (errorGuardar) return json({ error: "No pude registrar la confirmación." }, 502);
      if (!guardada) return json({ error: YA_CONFIRMADA }, 409);
      return json(resultado);
    }, salidas);
  } catch {
    return salidas.fallo();
  }
}
