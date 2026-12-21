// La respuesta guardada cierra con «Fuente: …» (la usa el panel docente para las
// métricas). Al alumno no se le muestra: aquí se quita solo para pintar y copiar.
const LINEA_FUENTE = /^[ \t]*Fuente:.*$/gim;
// Durante el streaming puede llegar a medias («\n\nFue»); se oculta para que no parpadee.
const FUENTE_A_MEDIAS = /\n\s*\n[ \t]*F(?:u(?:e(?:n(?:t(?:e)?)?)?)?)?$/;

// T56: la cola se mira solo en los últimos 200 caracteres y el final se recorta con trimEnd: con la regla
// sobre todo el texto, 12 000 saltos de línea tardaban 0,8 s en cada trozo del streaming.
const COLA = 200;

export function textoParaAlumno(texto: string, streaming = false): string {
  let limpio = texto.replace(LINEA_FUENTE, "");
  if (streaming) {
    const corte = Math.max(0, limpio.length - COLA);
    limpio = limpio.slice(0, corte) + limpio.slice(corte).replace(FUENTE_A_MEDIAS, "");
  }
  return limpio.trimEnd();
}
