"use server";

import { revalidatePath } from "next/cache";
import { FORMAS, type Marca } from "@/lib/refuerzos";
import { marcaDe, ultimoRefuerzo } from "@/lib/refuerzos-lectura";
import { createClient } from "@/lib/supabase/server";
import { SIN_TEMA, temaPorId } from "@/lib/temas";

/** `marca`: lo que quedó en la base. No viene si no se supo. */
type Resultado = { ok: boolean; mensaje?: string; marca?: Marca | null };

// Las dos usan la sesión de quien toca el botón: la base solo le deja cambiar los de sus secciones, y la fecha la pone ella.
export async function marcarTrabajado(seccion: string, tema: string, formas: string[]): Promise<Resultado> {
  const elegidas = FORMAS.map(([id]) => id).filter((id) => Array.isArray(formas) && formas.includes(id));
  if (tema === SIN_TEMA.id || !temaPorId(tema) || elegidas.length === 0) return { ok: false, mensaje: "No se pudo guardar." };
  const { data, error } = await (await createClient()).from("refuerzos")
    .insert({ seccion_id: seccion, tema, formas: elegidas }).select("id, fecha");
  if (error && error.code !== "23505") {
    console.error("marcar trabajado", error.code);
    return { ok: false, mensaje: "No se pudo guardar. Inténtalo de nuevo." };
  }
  revalidatePath("/docente");
  if (error) return { ok: false, mensaje: "Ya estaba marcado hoy.", marca: await ultimoRefuerzo(seccion, tema, false) };
  return { ok: true, marca: marcaDe(data[0]) };
}

export async function deshacerTrabajado(seccion: string, tema: string, id: string): Promise<Resultado> {
  const { data, error } = await (await createClient()).from("refuerzos").delete().eq("id", id).select("id");
  if (error) {
    console.error("deshacer trabajado", error.code);
    return { ok: false, mensaje: "No se pudo deshacer. Inténtalo de nuevo." };
  }
  revalidatePath("/docente");
  // Puede quedar la de otro día.
  const marca = await ultimoRefuerzo(seccion, tema, false);
  return data.length > 0 ? { ok: true, marca } : { ok: false, mensaje: "No se pudo deshacer.", marca };
}
