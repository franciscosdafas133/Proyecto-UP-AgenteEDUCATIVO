"use server";

import { revalidatePath } from "next/cache";
import { CAUSAS, MAX_NOTA } from "@/lib/desarrollador";
import { createClient } from "@/lib/supabase/server";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function resultado(accion: string, error: { code?: string } | null): { ok: boolean } {
  if (error) {
    console.error(`desarrollador ${accion}`, error.code);
    return { ok: false };
  }
  revalidatePath("/desarrollador");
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

/** Marca una respuesta «Por corregir» o cambia su marca. Sin causa, la quita. */
export async function marcar(formData: FormData): Promise<{ ok: boolean }> {
  const turno = String(formData.get("turno") ?? "");
  const causa = String(formData.get("causa") ?? "");
  const nota = String(formData.get("nota") ?? "").trim();
  if (!UUID.test(turno) || (causa && !(causa in CAUSAS)) || nota.length > MAX_NOTA) return { ok: false };
  const supabase = await createClient();
  const { error } = await supabase.rpc("equipo_marcar", {
    p_turno: turno, p_causa: causa || null, p_nota: nota, p_resuelta: formData.get("resuelta") === "1",
  });
  return resultado("marcar", error);
}
