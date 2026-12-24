/** Avisos del login cuando el regreso de Google o el callback no completan el ingreso. */
export function avisoDeIngreso(codigo: string | null): string {
  if (codigo === "dominio") {
    return "Usa tu cuenta de Google de la Universidad del Pacífico (@alum.up.edu.pe o @up.edu.pe).";
  }
  if (codigo === "alta") {
    return "No pudimos crear tu cuenta. Solo entran cuentas de la Universidad del Pacífico. Si la tuya es de la universidad, inténtalo otra vez; si vuelve a pasar, avisa a tu docente.";
  }
  if (codigo === "codigo" || codigo === "acceso") {
    return "No se pudo completar el ingreso. Intenta de nuevo.";
  }
  return "";
}

/** Galleta con la página que se pidió sin sesión: la pone el middleware y la leen los dos ingresos.
 *  No va en la URL de regreso, que tiene que coincidir con la lista de Supabase. */
export const GALLETA_DESTINO = "eduka-destino";

/** URL a la que Google y Supabase devuelven al alumno. Tiene que estar en la lista de redirecciones. */
export function urlCallback(origen: string): string {
  return `${origen.replace(/\/$/, "")}/auth/callback`;
}
