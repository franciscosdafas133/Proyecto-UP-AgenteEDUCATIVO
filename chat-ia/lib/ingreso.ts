/** Avisos del login cuando el regreso de Google o el callback no completan el ingreso. */
export function avisoDeIngreso(codigo: string | null): string {
  if (codigo === "dominio") {
    return "Usa tu cuenta de Google de la Universidad del Pacífico (@alum.up.edu.pe o @up.edu.pe).";
  }
  if (codigo === "codigo" || codigo === "acceso") {
    return "No se pudo completar el ingreso. Intenta de nuevo.";
  }
  return "";
}

/** URL a la que Google y Supabase devuelven al alumno. Tiene que estar en la lista de redirecciones. */
export function urlCallback(origen: string): string {
  return `${origen.replace(/\/$/, "")}/auth/callback`;
}
