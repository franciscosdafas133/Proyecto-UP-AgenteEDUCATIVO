"use server";

import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { CAUSAS, MAX_NOTA, type Marca } from "@/lib/desarrollador";
import { COOKIE_OCULTAR, esEquipo } from "@/lib/desarrollador-datos";
import { createClient } from "@/lib/supabase/server";
import type { Json } from "@/lib/supabase/database.types";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function resultado(accion: string, error: { code?: string } | null): { ok: boolean } {
  if (error) {
    console.error(`desarrollador ${accion}`, error.code);
    return { ok: false };
  }
  revalidatePath("/desarrollador", "layout");
  return { ok: true };
}

// El equipo confirma o descarta un error detectado por la IA. Las dos funciones de la base
// vuelven a comprobar que quien llama es del equipo y entró con Google.
export async function validarEtiqueta(formData: FormData): Promise<{ ok: boolean }> {
  const turno = String(formData.get("turno") ?? "");
  const ok = String(formData.get("ok") ?? "");
  if (!UUID.test(turno) || !["1", "0", ""].includes(ok)) return { ok: false };
  const supabase = await createClient();
  const { error } = await supabase.rpc("validar_etiqueta", {
    p_turno: turno,
    p_ok: ok === "" ? null : ok === "1",
  });
  return resultado("validar", error);
}

/**
 * Marca una respuesta «Por corregir» o cambia su marca. Sin causa, la quita. «antes» es la marca que veía quien guarda:
 * si otra persona la cambió, no se guarda nada y vuelve la «actual» (null si la quitó).
 */
export async function marcar(formData: FormData): Promise<{ ok: boolean; actual?: Marca | null }> {
  const turno = String(formData.get("turno") ?? "");
  const causa = String(formData.get("causa") ?? "");
  // Al enviar el formulario, el navegador cambia cada salto de línea por \r\n.
  const nota = String(formData.get("nota") ?? "").replace(/\r\n/g, "\n").trim();
  if (!UUID.test(turno) || (causa && !(causa in CAUSAS)) || nota.length > MAX_NOTA) return { ok: false };
  let antes: Json;
  try {
    antes = JSON.parse(String(formData.get("antes")));
  } catch {
    return { ok: false };
  }
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("centro_marcar", {
    p_turno: turno, p_antes: antes, p_causa: causa || null, p_nota: nota, p_resuelta: formData.get("resuelta") === "1",
  });
  const { guardada, actual } = (data ?? {}) as { guardada?: boolean; actual?: Marca | null };
  if (!error && !guardada) {
    return { ok: false, actual: actual ? { causa: actual.causa, nota: actual.nota, resuelta: actual.resuelta } : null };
  }
  // Sin revalidar: Marcar vuelve a pintar la página cuando no queda nada sin guardar.
  if (error) console.error("desarrollador marcar", error.code);
  return { ok: !error };
}

/** Recuerda en este navegador si los nombres van ocultos. */
export async function ocultarNombres(formData: FormData): Promise<void> {
  if (!(await esEquipo())) return;
  const galletas = await cookies();
  if (formData.get("ocultar") === "1") galletas.set(COOKIE_OCULTAR, "1", { httpOnly: true, sameSite: "lax", maxAge: 365 * 24 * 60 * 60 });
  else galletas.delete(COOKIE_OCULTAR);
  revalidatePath("/desarrollador", "layout");
}
