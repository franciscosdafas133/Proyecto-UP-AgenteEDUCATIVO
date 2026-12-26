// Si el servidor rechaza porque falta aceptar el aviso vigente, recarga la página:
// la portada muestra el aviso en lugar del chat. Lo mismo si la cuenta dejó de estar inscrita: lleva a /sin-acceso.
export async function faltaAviso(res: Response) {
  if (res.status !== 403) return false;
  const cuerpo: unknown = await res.clone().json().catch(() => null);
  if (!cuerpo || typeof cuerpo !== "object" || !("error" in cuerpo)) return false;
  if (cuerpo.error !== "aviso" && cuerpo.error !== "inscripcion") return false;
  window.location.reload();
  return true;
}
