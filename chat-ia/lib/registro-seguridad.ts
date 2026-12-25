import "server-only";
import { createHash, createHmac } from "node:crypto";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

// T15: registro de intentos bloqueados en public.intentos_seguridad (migración 20261220110000).
// Nunca lleva texto del estudiante ni del modelo: solo tipo, ruta, una categoría corta de identificador
// y una huella del usuario.
//
// Huella: sha256(`${user.id}:${pimienta}`) en hexadecimal. La pimienta es REGISTRO_PIMIENTA si está
// definida; si no, HMAC-SHA256(SUPABASE_SECRET_KEY, ETIQUETA_PIMIENTA) en hexadecimal. Así cada despliegue
// tiene una pimienta estable sin otra variable, y quien solo ve la tabla no puede volver a la cuenta.
// Si cambia la pimienta (o la clave secreta sin REGISTRO_PIMIENTA), las huellas nuevas no coinciden con
// las anteriores: solo se pierde la continuidad de los conteos por usuario.

export type TipoIntento = "detector" | "canario" | "filtro_salida" | "corrector_invalido" | "cupo" | "tamano";
export type RutaIntento = "chat" | "foto" | "practica" | "quiz";

export const ETIQUETA_PIMIENTA = "eduka:registro-seguridad:pimienta:v1";
const CATEGORIA = /^[a-z0-9_]{1,40}$/;

type Servicio = ReturnType<typeof crearServicio>;
type ClienteSesion = Awaited<ReturnType<typeof createClient>>;

function pimienta(): string | null {
  const propia = process.env.REGISTRO_PIMIENTA;
  if (propia) return propia;
  const clave = process.env.SUPABASE_SECRET_KEY;
  if (!clave) return null;
  return createHmac("sha256", clave).update(ETIQUETA_PIMIENTA).digest("hex");
}

/** Huella estable del usuario (null sin pimienta). No es el id ni se puede revertir sin la pimienta. */
export function huellaUsuario(usuarioId: string): string | null {
  const sal = pimienta();
  if (!sal) return null;
  return createHash("sha256").update(`${usuarioId}:${sal}`).digest("hex");
}

/**
 * Traduce el `bloqueo` del evento final del motor al tipo de la tabla. El filtro de salida guarda su detalle
 * (nombre_interno, instrucciones) como categoría; el detector, la que trae `bloqueo_categoria`.
 */
export function intentoDeBloqueo(bloqueo: unknown, categoriaDetector?: unknown): { tipo: TipoIntento; categoria: string | null } | null {
  if (typeof bloqueo !== "string" || !bloqueo) return null;
  const valida = (valor: unknown) => (typeof valor === "string" && CATEGORIA.test(valor) ? valor : null);
  if (bloqueo === "detector") return { tipo: "detector", categoria: valida(categoriaDetector) };
  if (bloqueo === "canario") return { tipo: "canario", categoria: null };
  return { tipo: "filtro_salida", categoria: valida(bloqueo) };
}

/** Lo que se bloquea en una cuenta de demostración es un ensayo. Si no se puede saber, no lo es. */
async function esDemo(usuarioId: string, servicio: NonNullable<Servicio>): Promise<boolean> {
  try {
    const { data } = await servicio.from("perfiles").select("es_demo").eq("user_id", usuarioId).maybeSingle();
    return data?.es_demo === true;
  } catch {
    return false;
  }
}

/**
 * Guarda un intento, salvo el de una cuenta de demostración. Nunca lanza ni demora la respuesta: quien llama no lo espera (`void`).
 * Un error queda en el registro solo con su código.
 */
export async function registrarIntento(
  datos: { tipo: TipoIntento; ruta: RutaIntento; usuarioId: string | null; categoria?: string | null },
  servicio: Servicio = crearServicio(),
): Promise<void> {
  try {
    if (!servicio || (datos.usuarioId && await esDemo(datos.usuarioId, servicio))) return;
    const categoria = datos.categoria && CATEGORIA.test(datos.categoria) ? datos.categoria : null;
    const { error } = await servicio.from("intentos_seguridad").insert({
      tipo: datos.tipo,
      ruta: datos.ruta,
      categoria,
      usuario_hash: datos.usuarioId ? huellaUsuario(datos.usuarioId) : null,
    });
    if (error) console.error("registro seguridad", error.code);
  } catch {
    console.error("registro seguridad", "excepcion");
  }
}

/** Para rutas que rechazan antes de tener al usuario (413): lo lee de la sesión y registra. */
export async function registrarIntentoSesion(
  tipo: TipoIntento,
  ruta: RutaIntento,
  supabase?: ClienteSesion,
): Promise<void> {
  try {
    const cliente = supabase ?? await createClient();
    const { data: { user } } = await cliente.auth.getUser();
    await registrarIntento({ tipo, ruta, usuarioId: user?.id ?? null });
  } catch {
    console.error("registro seguridad", "sesion");
  }
}
