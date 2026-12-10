import { crearServicio } from "./supabase/servicio";

// Si hay datos de prueba creados por el interruptor de la sala. Solo para componentes
// del servidor: usa la clave secreta y el docente no tiene acceso a la tabla de registro.
export async function datosPruebaActivos(): Promise<boolean> {
  const servicio = crearServicio();
  if (!servicio) return false;
  const { count, error } = await servicio.from("datos_prueba").select("id", { count: "exact", head: true });
  if (error) {
    console.error("datos de prueba estado", error.code);
    return false;
  }
  return (count ?? 0) > 0;
}
