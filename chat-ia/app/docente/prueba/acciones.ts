"use server";

import { ITEM, MAX_COMENTARIO, PARTES, VEREDICTOS, type Marca, type Parte } from "@/lib/prueba-revision";
import { createClient } from "@/lib/supabase/server";

type Resultado = { ok: boolean; mensaje?: string };
const NO_SE_GUARDO = "No se guardó. Revise su conexión e inténtelo otra vez.";

/** Guarda lo que la docente marcó en una pantalla. Usa su sesión: la base solo le deja escribir sus propias filas. */
export async function guardarMarca(parte: Parte, item: string, marca: Marca): Promise<Resultado> {
  if (!PARTES.includes(parte) || typeof item !== "string" || !ITEM.test(item)) return { ok: false, mensaje: NO_SE_GUARDO };
  const contenido = VEREDICTOS.find((v) => v === marca?.contenido) ?? null;
  const diseno = marca?.diseno === "si" || marca?.diseno === "cambiar" ? marca.diseno : null;
  const comentario = typeof marca?.comentario === "string" ? marca.comentario.slice(0, MAX_COMENTARIO) : "";
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return { ok: false, mensaje: "Su sesión se cerró. Entre otra vez." };
  const cambios = { contenido, diseno, comentario, actualizado: new Date().toISOString() };
  // Primero se actualiza; si no había fila, se crea. (Un upsert reescribiría parte e item, que no se pueden cambiar.)
  const { data, error } = await supabase.from("prueba_revision").update(cambios)
    .eq("docente", user.id).eq("parte", parte).eq("item", item).select("item");
  if (!error && data.length > 0) return { ok: true };
  const nueva = error ? { error } : await supabase.from("prueba_revision").insert({ parte, item, ...cambios });
  if (nueva.error) {
    console.error("guardar revisión de la prueba", nueva.error.code);
    return { ok: false, mensaje: nueva.error.code === "42501" ? "Solo una cuenta docente puede guardar la revisión." : NO_SE_GUARDO };
  }
  return { ok: true };
}
