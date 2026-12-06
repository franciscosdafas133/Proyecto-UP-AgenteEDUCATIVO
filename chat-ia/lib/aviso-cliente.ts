// Si el servidor rechaza porque falta aceptar el aviso vigente, recarga la página:
// la portada muestra el aviso en lugar del chat.
export async function faltaAviso(res: Response) {
  if (res.status !== 403) return false;
  const cuerpo: unknown = await res.clone().json().catch(() => null);
  if (!cuerpo || typeof cuerpo !== "object" || !("error" in cuerpo) || cuerpo.error !== "aviso") return false;
  window.location.reload();
  return true;
}
