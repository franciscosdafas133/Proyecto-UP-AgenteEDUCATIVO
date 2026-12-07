import type { SupabaseClient } from "@supabase/supabase-js";
import type { Database } from "@/lib/supabase/database.types";

type Cliente = Pick<SupabaseClient<Database>, "rpc">;
type Seccion = { id: string; nombre: string };

export function seleccionarSeccion(solicitada: string | string[] | undefined, propias: Seccion[]) {
  if (solicitada === undefined || solicitada === "") return undefined;
  return propias.find(({ id }) => id === solicitada)?.id ?? null;
}

export function leerTurnosDocente(supabase: Cliente, dias: number, seccion?: string) {
  return supabase.rpc("turnos_docente", { p_dias: dias, p_seccion: seccion });
}

export function leerPanelDocente(supabase: Cliente, dias: number, seccion?: string) {
  const alcance = { p_seccion: seccion };
  return Promise.all([
    leerTurnosDocente(supabase, dias, seccion),
    supabase.rpc("pruebas_docente", alcance),
    supabase.rpc("practicas_docente", { ...alcance, p_dias: dias }),
    supabase.rpc("quiz_practico_docente", { ...alcance, p_dias: dias }),
    supabase.rpc("fotos_docente", alcance),
    supabase.rpc("foto_errores_docente", { ...alcance, p_dias: 7 }),
  ]);
}

export function leerHiloDocente(supabase: Cliente, sesion: string, seccion?: string) {
  return supabase.rpc("hilo_docente", { p_sesion: sesion, p_seccion: seccion });
}
