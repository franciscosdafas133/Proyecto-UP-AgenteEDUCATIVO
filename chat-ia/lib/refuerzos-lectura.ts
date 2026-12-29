import type { Refuerzo } from "./refuerzos";
import { createClient } from "./supabase/server";
import { crearServicio } from "./supabase/servicio";

/** La última vez que se marcó el tema en la sección. `paraEquipo` lee con la clave del servidor: solo tras comprobar `esEquipo()`. */
export async function ultimoRefuerzo(seccion: string, tema: string, paraEquipo: boolean): Promise<Refuerzo | null> {
  const cliente = paraEquipo ? crearServicio() : await createClient();
  const { data, error } = await cliente?.from("refuerzos").select("id, fecha").eq("seccion_id", seccion).eq("tema", tema)
    .order("fecha", { ascending: false }).limit(1).maybeSingle() ?? { data: null, error: { code: "falta la clave del servidor" } };
  // Sin la migración la portada se ve igual que sin marcas.
  if (error) console.error("docente refuerzos", error.code);
  return data;
}
