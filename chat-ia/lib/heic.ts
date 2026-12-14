// Las fotos del iPhone/Mac llegan en HEIC/HEIF. Safari las decodifica de forma nativa;
// Chrome y Firefox no, así que ahí las convertimos a JPEG en el navegador con heic-to
// (se carga solo cuando hace falta: pesa ~3 MB).
export const EXT_HEIC = /\.(heic|heif)$/i;

export function esHeic(archivo: { type: string; name: string }): boolean {
  return /^image\/hei[cf](-sequence)?$/i.test(archivo.type) || EXT_HEIC.test(archivo.name);
}

export const AVISO_HEIC =
  "No pude abrir esta foto HEIC (el formato del iPhone). En el Mac usa Vista Previa → Archivo → Exportar → JPEG y vuelve a cargarla.";

export function mensajeDecodificacion(archivo: { type: string; name: string }): string {
  return esHeic(archivo) ? AVISO_HEIC : "No se pudo leer la imagen. Prueba con una foto JPEG o PNG.";
}

/** Convierte una foto HEIC a JPEG. Devuelve null si el archivo no es HEIC. */
export async function convertirHeic(archivo: File): Promise<Blob | null> {
  const { heicTo, isHeic } = await import("heic-to/csp");
  if (!esHeic(archivo) && !(await isHeic(archivo))) return null;
  try {
    return await heicTo({ blob: archivo, type: "image/jpeg", quality: 0.92 });
  } catch {
    throw new Error(AVISO_HEIC);
  }
}

/** Decodifica una imagen; si el navegador no puede y es HEIC, la convierte primero. */
export async function decodificarConRespaldo(archivo: File): Promise<ImageBitmap> {
  try {
    return await createImageBitmap(archivo);
  } catch {
    const jpeg = await convertirHeic(archivo).catch((err: unknown) => {
      throw err instanceof Error ? err : new Error(mensajeDecodificacion(archivo));
    });
    if (!jpeg) throw new Error(mensajeDecodificacion(archivo));
    return createImageBitmap(jpeg);
  }
}
