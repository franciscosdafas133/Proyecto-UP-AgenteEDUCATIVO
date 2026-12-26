import type { SupabaseClient } from "@supabase/supabase-js";
import type { Database } from "@/lib/supabase/database.types";

export type Acceso = "pasa" | "fuera" | "sin respuesta";

/** ¿Esta cuenta puede usar EDÜKA? Lo decide la base (public.exigir_inscrito). Si no contesta, ni pasa ni se le dice que no está inscrita. */
export async function comprobarAcceso(supabase: SupabaseClient<Database>): Promise<Acceso> {
  try {
    const { error } = await supabase.rpc("exigir_inscrito").abortSignal(AbortSignal.timeout(10_000));
    // PGRST202: la base no tiene la función (migración pendiente o deshecha), así que tampoco hay nada encendido.
    if (!error || error.code === "PGRST202") return "pasa";
    if (error.code === "42501" && error.message === "no inscrito") return "fuera";
    console.error("acceso", error.code);
  } catch {
    console.error("acceso sin respuesta");
  }
  return "sin respuesta";
}
