"use server";

import { revalidatePath } from "next/cache";
import { createClient } from "@/lib/supabase/server";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

// El docente confirma o descarta un error detectado por la IA. La función de la
// base vuelve a comprobar que quien llama es docente.
export async function validarEtiqueta(formData: FormData): Promise<{ ok: boolean }> {
  const turno = String(formData.get("turno") ?? "");
  const ok = String(formData.get("ok") ?? "");
  if (!UUID.test(turno) || !["1", "0", ""].includes(ok)) return { ok: false };
  const supabase = await createClient();
  const { error } = await supabase.rpc("validar_etiqueta", {
    p_turno: turno,
    p_ok: ok === "" ? null : ok === "1",
  });
  if (error) {
    console.error("docente validar", error.code);
    return { ok: false };
  }
  revalidatePath("/docente");
  return { ok: true };
}
