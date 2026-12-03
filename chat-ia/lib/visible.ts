// La respuesta guardada cierra con «Fuente: …» (la usa el panel docente para las
// métricas). Al alumno no se le muestra: aquí se quita solo para pintar y copiar.
const LINEA_FUENTE = /^[ \t]*Fuente:.*$/gim;
// Durante el streaming puede llegar a medias («\n\nFue»); se oculta para que no parpadee.
const FUENTE_A_MEDIAS = /\n\s*\n[ \t]*F(?:u(?:e(?:n(?:t(?:e)?)?)?)?)?$/;

export function textoParaAlumno(texto: string, streaming = false): string {
  let limpio = texto.replace(LINEA_FUENTE, "");
  if (streaming) limpio = limpio.replace(FUENTE_A_MEDIAS, "");
  return limpio.replace(/\s+$/, "");
}
