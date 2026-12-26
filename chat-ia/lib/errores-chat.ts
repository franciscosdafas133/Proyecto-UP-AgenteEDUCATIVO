export const MAX_MENSAJE = 4000;
const DESDE_CONTADOR = 3500;

/** Largo de lo que se envía, en puntos de código: así cuentan también zod en el servidor y Python. */
export function largoMensaje(texto: string): number {
  return [...texto.trim()].length;
}

/** 0: lejos del límite. 1: cerca. 2: pasado. */
export function tramoContador(largo: number): 0 | 1 | 2 {
  return largo > MAX_MENSAJE ? 2 : largo >= DESDE_CONTADOR ? 1 : 0;
}

export function textoContador(largo: number): string {
  const tramo = tramoContador(largo);
  if (tramo === 0) return "";
  if (tramo === 1) return `${largo} de ${MAX_MENSAJE} caracteres`;
  const sobra = largo - MAX_MENSAJE;
  return sobra === 1 ? "Sobra 1 carácter" : `Sobran ${sobra} caracteres`;
}

export const ERRORES = {
  sesion: "Tu sesión se cerró.",
  internet: "Sin conexión: revisa tu internet.",
  lleno: "Hay muchos alumnos ahora: intenta en un minuto.",
  tope: "Llegaste al máximo de mensajes de esta hora.",
  cortada: "La respuesta se cortó.",
  general: "No se pudo obtener respuesta.",
} as const;

// Avisos de /api/chat que ya dicen qué hacer: se muestran tal cual.
const DEL_SERVIDOR = ["Todavía estoy respondiendo", "Vuelve a adjuntar", "Esta función está en pausa"];

/** Qué decirle al alumno si /api/chat no dio una respuesta; null si la dio. */
export async function errorDeRespuesta(res: Response): Promise<string | null> {
  // Sin sesión, el middleware manda el pedido a /login (termina en 200) antes de que llegue a la ruta.
  if (res.status === 401 || (res.redirected && new URL(res.url).pathname === "/login")) return ERRORES.sesion;
  if (res.ok) return null;
  if (res.status === 413) return "El archivo adjunto es demasiado grande.";
  const detalle = (await res.text().catch(() => "")).trim();
  if (DEL_SERVIDOR.some((inicio) => detalle.startsWith(inicio))) return detalle;
  // La ruta usa 429 para los dos casos; solo el texto los distingue.
  if (res.status === 429) return detalle.startsWith("Llegaste al máximo") ? ERRORES.tope : ERRORES.lleno;
  return ERRORES.general;
}
