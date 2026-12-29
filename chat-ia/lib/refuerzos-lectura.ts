import { hoy } from "./calendario";
import { diaTrabajado, type Marca } from "./refuerzos";
import { createClient } from "./supabase/server";
import { crearServicio } from "./supabase/servicio";

/** Lo que muestra la tarjeta de un registro de la base. */
export const marcaDe = ({ id, fecha }: { id: string; fecha: string }): Marca => ({ id, dia: diaTrabajado(fecha), deHoy: fecha === hoy() });

/** La última vez que se marcó el tema en la sección. `paraEquipo` lee con la clave del servidor: solo tras comprobar `esEquipo()`. */
export async function ultimoRefuerzo(seccion: string, tema: string, paraEquipo: boolean): Promise<Marca | null> {
  const cliente = paraEquipo ? crearServicio() : await createClient();
  const { data, error } = await cliente?.from("refuerzos").select("id, fecha").eq("seccion_id", seccion).eq("tema", tema)
    .order("fecha", { ascending: false }).limit(1).maybeSingle() ?? { data: null, error: { code: "falta la clave del servidor" } };
  // Sin la migración la portada se ve igual que sin marcas.
  if (error) console.error("docente refuerzos", error.code);
  return data && marcaDe(data);
}
