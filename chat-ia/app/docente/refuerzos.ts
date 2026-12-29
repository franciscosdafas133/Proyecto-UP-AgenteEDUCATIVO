"use server";

import { revalidatePath } from "next/cache";
import { FORMAS } from "@/lib/refuerzos";
import { createClient } from "@/lib/supabase/server";
import { SIN_TEMA, temaPorId } from "@/lib/temas";

type Resultado = { ok: boolean; mensaje?: string };

// Las dos usan la sesión de quien toca el botón: la base solo le deja cambiar los de sus secciones, y la fecha la pone ella.
export async function marcarTrabajado(seccion: string, tema: string, formas: string[]): Promise<Resultado> {
  const elegidas = FORMAS.map(([id]) => id).filter((id) => Array.isArray(formas) && formas.includes(id));
  if (tema === SIN_TEMA.id || !temaPorId(tema) || elegidas.length === 0) return { ok: false, mensaje: "No se pudo guardar." };
  const { error } = await (await createClient()).from("refuerzos").insert({ seccion_id: seccion, tema, formas: elegidas });
  if (error && error.code !== "23505") {
    console.error("marcar trabajado", error.code);
    return { ok: false, mensaje: "No se pudo guardar. Inténtalo de nuevo." };
  }
  revalidatePath("/docente");
  return error ? { ok: false, mensaje: "Ya estaba marcado hoy." } : { ok: true };
}

export async function deshacerTrabajado(id: string): Promise<Resultado> {
  const { data, error } = await (await createClient()).from("refuerzos").delete().eq("id", id).select("id");
  if (error) {
    console.error("deshacer trabajado", error.code);
    return { ok: false, mensaje: "No se pudo deshacer. Inténtalo de nuevo." };
  }
  revalidatePath("/docente");
  return data.length > 0 ? { ok: true } : { ok: false, mensaje: "No se pudo deshacer." };
}
