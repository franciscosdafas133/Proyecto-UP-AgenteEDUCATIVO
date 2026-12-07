import { createHash, randomBytes } from "node:crypto";
import { z } from "zod";
import { exigirAviso } from "@/lib/aviso";
import { pedirJSON, usarServidor } from "@/lib/pluma-servicio";
import { soltarCupoPractica, tomarCupoPractica } from "@/lib/practica";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

export const runtime = "nodejs";
export const maxDuration = 120;
const MAX_JPEG = 620_000;

const lectura = z.object({ ok: z.literal(true), legible: z.boolean(), texto: z.string().max(5000) });
const revision = z.object({
  ok: z.literal(true), comentario: z.string(), solucion: z.string(),
  errores: z.array(z.object({
    tipo: z.string(), tema: z.string(), fragmento: z.string(), correccion: z.string(), pagina: z.number().nullable(),
  })),
});
const confirmacion = z.object({
  id: z.string().uuid(), token: z.string().regex(/^[\da-f]{48}$/), corregida: z.boolean(),
  texto: z.string().trim().min(1).max(5000), tema: z.string().max(30).optional(),
  destino: z.enum(["revision", "quiz"]),
});

export type RevisionFoto = z.infer<typeof revision>;

function json(cuerpo: unknown, status = 200) {
  return Response.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

function comprobante(usuario: string, token: string) {
  return createHash("sha256").update(`${usuario}:${token}`).digest("hex");
}

async function jpeg(req: Request) {
  if (Number(req.headers.get("content-length")) > MAX_JPEG) return null;
  const lector = req.body?.getReader();
  if (!lector) return null;
  const partes: Uint8Array[] = [];
  let largo = 0;
  try {
    for (;;) {
      const { done, value } = await lector.read();
      if (done) break;
      largo += value.byteLength;
      if (largo > MAX_JPEG) {
        await lector.cancel();
        return null;
      }
      partes.push(value);
    }
  } finally {
    lector.releaseLock();
  }
  const bytes = Buffer.concat(partes, largo);
  if (bytes[0] !== 0xff || bytes[1] !== 0xd8 || bytes[2] !== 0xff) return null;
  return bytes;
}

export async function POST(req: Request) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const sinAviso = await exigirAviso(supabase, user.id);
  if (sinAviso) return sinAviso;
  const servicio = crearServicio();
  if (!servicio || !usarServidor()) return json({ error: "La revisión de fotos no está disponible." }, 503);
  if (!tomarCupoPractica()) return json({ error: "Pluma está ocupada. Intenta en unos segundos." }, 429);
  try {
    if (req.headers.get("content-type") === "image/jpeg") {
      const imagen = await jpeg(req);
      if (!imagen) return json({ error: "Elige una imagen JPEG o PNG, o un PDF de una página." }, 400);
      const [{ data: perfil, error: errorPerfil }, { data: curso, error: errorCurso }] = await Promise.all([
        supabase.from("perfiles").select("rol, es_demo").eq("user_id", user.id).maybeSingle(),
        supabase.from("cursos").select("id").limit(1).maybeSingle(),
      ]);
      if (errorPerfil || errorCurso || !curso) return json({ error: "No pude abrir la revisión de fotos." }, 502);
      const token = randomBytes(24).toString("hex");
      const { data: foto, error } = await servicio.from("foto_metricas").insert({
        comprobante: comprobante(user.id, token), estado: "pendiente", user_id: user.id, curso_id: curso.id,
        de_prueba: perfil?.rol === "docente" || perfil?.es_demo === true,
      }).select("id").single();
      if (error || !foto) return json({ error: "No pude registrar la carga." }, 502);
      const motor = lectura.parse(await pedirJSON("/v1/foto", { accion: "leer", imagen: imagen.toString("base64") }, req.signal, 90_000));
      if (!motor.legible) {
        await servicio.from("foto_metricas").update({ estado: "ilegible" }).eq("id", foto.id);
        return json({ legible: false });
      }
      return json({ legible: true, texto: motor.texto, id: foto.id, token });
    }

    const entrada = confirmacion.safeParse(await req.json().catch(() => null));
    if (!entrada.success) return json({ error: "Revisa la transcripción antes de continuar." }, 400);
    const { id, token, corregida, texto, tema, destino } = entrada.data;
    const sello = comprobante(user.id, token);
    const { data: foto, error } = await servicio.from("foto_metricas").select("estado")
      .eq("id", id).eq("comprobante", sello).maybeSingle();
    if (error) return json({ error: "No pude cargar la transcripción." }, 502);
    if (!foto || foto.estado === "ilegible") return json({ error: "No encontré esa transcripción." }, 404);
    const resultado = destino === "revision"
      ? revision.parse(await pedirJSON("/v1/foto", { accion: "revisar", texto, tema }, req.signal, 110_000))
      : null;
    const errores = resultado?.errores.map(({ tema, tipo }) => ({ tema, tipo })) ?? [];
    const { error: errorGuardar } = await servicio.from("foto_metricas").update({
      estado: corregida ? "corregida" : "primera", errores,
    }).eq("id", id).eq("comprobante", sello).eq("estado", "pendiente");
    if (errorGuardar) return json({ error: "No pude registrar la confirmación." }, 502);
    return json(resultado ?? { ok: true });
  } catch {
    if (req.signal.aborted) return json({ error: "Solicitud cancelada." }, 499);
    return json({ error: "No pude completar la revisión. Puedes reintentar." }, 502);
  } finally {
    soltarCupoPractica();
  }
}
