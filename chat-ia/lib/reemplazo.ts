// Cuando el cierre de Pluma no continúa lo ya mostrado (p. ej. el modelo marcó «sin soporte» a media
// frase), el servidor manda este separador seguido del mensaje completo: se borra lo mostrado antes.
export const REEMPLAZO = "\u001e";

export function trasReemplazo(texto: string): string {
  const i = texto.lastIndexOf(REEMPLAZO);
  return i < 0 ? texto : texto.slice(i + REEMPLAZO.length);
}
