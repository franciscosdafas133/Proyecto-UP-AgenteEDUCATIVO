import { crearServicio } from "./supabase/servicio";

// Si hay datos de prueba creados por el interruptor de la sala. Solo para componentes
// del servidor: usa la clave secreta y el docente no tiene acceso a la tabla de registro.
// Cuenta solo los de este docente (T53); las filas viejas sin docente también cuentan, porque su interruptor las borra.
// `null`: no se pudo saber.
export async function datosPruebaActivos(docenteId: string): Promise<boolean | null> {
  // El id va dentro de un filtro de PostgREST: solo se acepta un uuid.
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(docenteId)) return null;
  const servicio = crearServicio();
  if (!servicio) return null;
  const { count, error } = await servicio.from("datos_prueba").select("id", { count: "exact", head: true })
    .or(`docente_id.eq.${docenteId},docente_id.is.null`);
  // Un HEAD con 404 llega sin error y sin cuenta.
  if (error || count === null) {
    console.error("datos de prueba estado", error?.code);
    return null;
  }
  return count > 0;
}
