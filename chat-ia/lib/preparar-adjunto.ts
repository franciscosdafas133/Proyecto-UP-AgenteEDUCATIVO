import { decodificarConRespaldo, mensajeDecodificacion } from "@/lib/heic";
import type { TipoAdjunto } from "@/lib/types";

export const MAX_TAMANO_ARCHIVO = 20 * 1024 * 1024;
export const MAX_BYTES_DOCX = 2_500_000;
export const MAX_BYTES_IMAGEN = 620_000;
export const MAX_TEXTO_ADJUNTO = 12_000;
export const MAX_PAGINAS_PDF_TEXTO = 10;
export const MAX_PAGINAS_PDF_IMAGEN = 3;
export const MIN_TEXTO_PDF_SELECCIONABLE = 30;
export const CONSULTA_ADJUNTO_DEFECTO = "Revisa este archivo adjunto.";

export const MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

const LADO_MAX = 2200;
const LADO_REDUCIDO = 1400;
const CONTROL_PROHIBIDO = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u200B-\u200D\uFEFF]/g;

export interface ImagenAdjunta {
  mimeType: "image/jpeg";
  datosBase64: string;
}

export type AdjuntoPayload =
  | {
      nombre: string;
      tipo: "texto";
      texto: string;
    }
  | {
      nombre: string;
      tipo: "imagen";
      imagenes: ImagenAdjunta[];
    }
  | {
      nombre: string;
      tipo: "pdf";
      texto?: string;
      imagenes?: ImagenAdjunta[];
      paginas?: number;
    }
  | {
      nombre: string;
      tipo: "documento";
      mimeType: typeof MIME_DOCX;
      datosBase64: string;
    };

const EXT_IMAGEN = /\.(jpe?g|png|webp|gif|bmp|avif|heic|heif)$/i;
const EXT_PDF = /\.pdf$/i;
const EXT_DOCX = /\.docx$/i;
const EXT_DOC_ANTIGUO = /\.doc$/i;
const EXT_TEXTO = /\.(txt|md|markdown|csv|tsv|json|xml|html?|rtf|tex|ya?ml|log|sql|py|js|jsx|ts|tsx|css|svg)$/i;

export function limpiarNombre(nombre: string): string {
  const limpio = nombre.replace(CONTROL_PROHIBIDO, "").replace(/[\r\n]+/g, " ").trim().slice(0, 180);
  return limpio || "archivo";
}

export function esImagenAdjunto(archivo: { type: string; name: string }): boolean {
  if (archivo.type === "image/svg+xml") return false;
  return archivo.type.startsWith("image/") || EXT_IMAGEN.test(archivo.name);
}

export function esPdfAdjunto(archivo: { type: string; name: string }): boolean {
  return archivo.type === "application/pdf" || EXT_PDF.test(archivo.name);
}

export function esDocxAdjunto(archivo: { type: string; name: string }): boolean {
  return archivo.type === MIME_DOCX || EXT_DOCX.test(archivo.name);
}

export function esDocAntiguo(archivo: { type: string; name: string }): boolean {
  return archivo.type === "application/msword" || (EXT_DOC_ANTIGUO.test(archivo.name) && !EXT_DOCX.test(archivo.name));
}

export function esTextoExplicito(archivo: { type: string; name: string }): boolean {
  return (
    archivo.type.startsWith("text/") ||
    archivo.type === "application/json" ||
    archivo.type === "application/xml" ||
    archivo.type === "application/javascript" ||
    archivo.type === "application/rtf" ||
    archivo.type === "image/svg+xml" ||
    EXT_TEXTO.test(archivo.name)
  );
}

export function clasificarArchivo(archivo: { type: string; name: string }): TipoAdjunto {
  if (esImagenAdjunto(archivo)) return "imagen";
  if (esPdfAdjunto(archivo)) return "pdf";
  if (esDocxAdjunto(archivo)) return "documento";
  return "texto";
}

export function etiquetaExtension(archivo: { type: string; name: string }): string {
  const ext = archivo.name.match(/\.([a-z0-9]{1,6})$/i)?.[1]?.toUpperCase();
  if (ext) return ext;
  if (esImagenAdjunto(archivo)) return "IMG";
  if (esPdfAdjunto(archivo)) return "PDF";
  if (esDocxAdjunto(archivo)) return "DOCX";
  return "TXT";
}

export function formatearTamano(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "";
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(bytes < 10 * 1024 ? 1 : 0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Validación rápida y síncrona al elegir, arrastrar o pegar un archivo. */
export function validarArchivoCliente(archivo: { size: number; type: string; name: string }): string | null {
  if (archivo.size === 0) return "El archivo está vacío.";
  if (archivo.size > MAX_TAMANO_ARCHIVO) return "El archivo supera el límite de 20 MB.";
  if (esDocAntiguo(archivo)) {
    return "Los archivos .doc antiguos no se pueden leer directamente. Guárdalo como .docx o PDF y vuelve a adjuntarlo.";
  }
  if (esDocxAdjunto(archivo) && archivo.size > MAX_BYTES_DOCX) {
    return "El documento Word (.docx) supera los 2,5 MB permitidos.";
  }
  return null;
}

export function bytesABase64(bytes: Uint8Array): string {
  const partes: string[] = [];
  const paso = 0x8000;
  for (let i = 0; i < bytes.length; i += paso) {
    partes.push(String.fromCharCode(...bytes.subarray(i, i + paso)));
  }
  return btoa(partes.join(""));
}

async function blobABase64(blob: Blob): Promise<string> {
  return bytesABase64(new Uint8Array(await blob.arrayBuffer()));
}

function medidas(ancho: number, alto: number, lado: number) {
  const escala = Math.min(1, lado / Math.max(ancho, alto));
  return {
    ancho: Math.max(1, Math.round(ancho * escala)),
    alto: Math.max(1, Math.round(alto * escala)),
  };
}

async function lienzoAJpegBase64(lienzo: HTMLCanvasElement): Promise<string> {
  for (const calidad of [0.86, 0.72, 0.56, 0.4]) {
    const blob = await new Promise<Blob | null>((ok) => lienzo.toBlob(ok, "image/jpeg", calidad));
    if (blob && blob.size <= MAX_BYTES_IMAGEN) return blobABase64(blob);
  }
  // Si aún excede el tamaño, reescala una vez a LADO_REDUCIDO y reintenta.
  if (Math.max(lienzo.width, lienzo.height) > LADO_REDUCIDO) {
    const menor = document.createElement("canvas");
    const { ancho, alto } = medidas(lienzo.width, lienzo.height, LADO_REDUCIDO);
    menor.width = ancho;
    menor.height = alto;
    const ctx = menor.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, ancho, alto);
      ctx.drawImage(lienzo, 0, 0, ancho, alto);
      for (const calidad of [0.72, 0.56, 0.4]) {
        const blob = await new Promise<Blob | null>((ok) => menor.toBlob(ok, "image/jpeg", calidad));
        if (blob && blob.size <= MAX_BYTES_IMAGEN) return blobABase64(blob);
      }
    }
  }
  throw new Error("La imagen sigue pesando demasiado tras comprimirla. Prueba con una resolución menor.");
}

async function decodificarImagen(archivo: File): Promise<{ fuente: CanvasImageSource; ancho: number; alto: number; cerrar: () => void }> {
  if (typeof createImageBitmap === "function") {
    const bmp = await decodificarConRespaldo(archivo);
    return { fuente: bmp, ancho: bmp.width, alto: bmp.height, cerrar: () => bmp.close() };
  }
  const url = URL.createObjectURL(archivo);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error(mensajeDecodificacion(archivo)));
      el.src = url;
    });
    return { fuente: img, ancho: img.naturalWidth, alto: img.naturalHeight, cerrar: () => URL.revokeObjectURL(url) };
  } catch (err) {
    URL.revokeObjectURL(url);
    throw err;
  }
}

async function prepararImagen(archivo: File): Promise<ImagenAdjunta> {
  const { fuente, ancho: w, alto: h, cerrar } = await decodificarImagen(archivo);
  try {
    const { ancho, alto } = medidas(w, h, LADO_MAX);
    const lienzo = document.createElement("canvas");
    lienzo.width = ancho;
    lienzo.height = alto;
    const ctx = lienzo.getContext("2d");
    if (!ctx) throw new Error("El navegador no pudo preparar la imagen.");
    // Fondo blanco para PNG/WebP transparentes al convertir a JPEG.
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, ancho, alto);
    ctx.drawImage(fuente, 0, 0, ancho, alto);
    return { mimeType: "image/jpeg", datosBase64: await lienzoAJpegBase64(lienzo) };
  } finally {
    cerrar();
  }
}

export function limpiarTextoExtraido(crudo: string, limite = MAX_TEXTO_ADJUNTO): string {
  const recortado = crudo.length > limite * 4 ? crudo.slice(0, limite * 4) : crudo;
  const limpio = recortado
    .replace(/\r\n?/g, "\n")
    .replace(CONTROL_PROHIBIDO, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
  if (limpio.length <= limite) return limpio;
  return limpio.slice(0, limite).trimEnd();
}

function textoDeItemsPdf(items: unknown[]): string {
  const partes: string[] = [];
  for (const item of items) {
    if (!item || typeof item !== "object" || !("str" in item)) continue;
    const str = String((item as { str: unknown }).str ?? "");
    const eol = "hasEOL" in item && Boolean((item as { hasEOL: unknown }).hasEOL);
    partes.push(str);
    partes.push(eol ? "\n" : " ");
  }
  return partes.join("").replace(/(?<![ \t])[ \t]+\n/g, "\n").replace(/[ \t]{2,}/g, " ").trim();
}

async function prepararPdf(archivo: File, nombre: string): Promise<AdjuntoPayload> {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
  const tarea = pdfjs.getDocument({
    data: await archivo.arrayBuffer(),
    enableXfa: false,
    isOffscreenCanvasSupported: false,
    disableWorkerRendering: true,
  });
  try {
    const pdf = await tarea.promise;
    const total = pdf.numPages;
    if (total < 1) throw new Error("El PDF no contiene páginas.");

    const limiteTexto = Math.min(total, MAX_PAGINAS_PDF_TEXTO);
    const paginasTexto: string[] = [];
    const paginasEscaneadas: number[] = [];
    for (let n = 1; n <= limiteTexto; n += 1) {
      const pagina = await pdf.getPage(n);
      try {
        const contenido = await pagina.getTextContent();
        const textoPag = textoDeItemsPdf(contenido.items);
        if (textoPag.replace(/\s+/g, "").length >= MIN_TEXTO_PDF_SELECCIONABLE) {
          paginasTexto.push(total > 1 ? `--- Página ${n} ---\n${textoPag}` : textoPag);
        } else {
          if (textoPag) paginasTexto.push(total > 1 ? `--- Página ${n} ---\n${textoPag}` : textoPag);
          paginasEscaneadas.push(n);
        }
      } finally {
        pagina.cleanup?.();
      }
    }
    const unido = limpiarTextoExtraido(paginasTexto.join("\n\n"));
    const tieneTexto = unido.replace(/\s+/g, "").length >= MIN_TEXTO_PDF_SELECCIONABLE;
    const paginasReportadas = Math.min(total, 500);
    if (tieneTexto && paginasEscaneadas.length === 0) {
      return { nombre, tipo: "pdf", texto: unido, paginas: paginasReportadas };
    }

    // PDF escaneado o híbrido: renderiza hasta MAX_PAGINAS_PDF_IMAGEN páginas sin texto seleccionable como JPEG.
    const aRenderizar = (tieneTexto ? paginasEscaneadas : Array.from({ length: Math.min(total, MAX_PAGINAS_PDF_IMAGEN) }, (_, i) => i + 1))
      .slice(0, MAX_PAGINAS_PDF_IMAGEN);
    const imagenes: ImagenAdjunta[] = [];
    for (const n of aRenderizar) {
      const pagina = await pdf.getPage(n);
      try {
        const original = pagina.getViewport({ scale: 1 });
        const escala = LADO_MAX / Math.max(1, original.width, original.height);
        const viewport = pagina.getViewport({ scale: escala });
        const lienzo = document.createElement("canvas");
        lienzo.width = Math.max(1, Math.ceil(viewport.width));
        lienzo.height = Math.max(1, Math.ceil(viewport.height));
        await pagina.render({ canvas: lienzo, viewport, background: "#fff" }).promise;
        imagenes.push({ mimeType: "image/jpeg", datosBase64: await lienzoAJpegBase64(lienzo) });
      } finally {
        pagina.cleanup?.();
      }
    }
    return {
      nombre,
      tipo: "pdf",
      ...(tieneTexto ? { texto: unido } : {}),
      ...(imagenes.length ? { imagenes } : {}),
      paginas: paginasReportadas,
    };
  } finally {
    await tarea.destroy();
  }
}

export function pareceTextoUtf8(bytes: Uint8Array): boolean {
  const muestra = bytes.subarray(0, Math.min(bytes.length, 8192));
  if (muestra.length === 0) return false;
  let controles = 0;
  for (let i = 0; i < muestra.length; i += 1) {
    const b = muestra[i];
    if (b === 0) return false;
    if (b < 0x09 || (b > 0x0d && b < 0x20)) controles += 1;
  }
  if (controles / muestra.length > 0.05) return false;
  try {
    new TextDecoder("utf-8", { fatal: true }).decode(muestra);
    return true;
  } catch {
    return false;
  }
}

async function prepararTexto(archivo: File, nombre: string): Promise<AdjuntoPayload> {
  const bytes = new Uint8Array(await archivo.arrayBuffer());
  if (!esTextoExplicito(archivo) && !pareceTextoUtf8(bytes)) {
    throw new Error(
      "No se puede leer este formato de archivo. Adjunta una imagen, un PDF, un documento Word (.docx) o un archivo de texto (.txt, .md, .csv).",
    );
  }
  // Incluso con extensión de texto, rechaza binarios con bytes nulos (ej. un binario renombrado a .txt).
  if (bytes.subarray(0, Math.min(bytes.length, 8192)).includes(0)) {
    throw new Error("El archivo no contiene texto legible.");
  }
  let decodificado: string;
  try {
    decodificado = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    // Fallback Latin-1 para archivos .txt/.csv guardados en Windows-1252.
    if (!esTextoExplicito(archivo)) {
      throw new Error(
        "No se puede leer este formato de archivo. Adjunta una imagen, un PDF, un documento Word (.docx) o un archivo de texto (.txt, .md, .csv).",
      );
    }
    decodificado = new TextDecoder("iso-8859-1").decode(bytes);
  }
  const texto = limpiarTextoExtraido(decodificado);
  if (!texto) throw new Error("El archivo no contiene texto legible.");
  return { nombre, tipo: "texto", texto };
}

export async function prepararAdjunto(archivo: File): Promise<AdjuntoPayload> {
  const error = validarArchivoCliente(archivo);
  if (error) throw new Error(error);
  const nombre = limpiarNombre(archivo.name);

  if (esImagenAdjunto(archivo)) {
    return { nombre, tipo: "imagen", imagenes: [await prepararImagen(archivo)] };
  }
  if (esPdfAdjunto(archivo)) {
    return prepararPdf(archivo, nombre);
  }
  if (esDocxAdjunto(archivo)) {
    const bytes = new Uint8Array(await archivo.arrayBuffer());
    // Un .docx válido es un archivo ZIP (firma PK\x03\x04) de al menos 22 bytes.
    if (bytes.length < 22 || bytes[0] !== 0x50 || bytes[1] !== 0x4b || bytes[2] !== 0x03 || bytes[3] !== 0x04) {
      throw new Error("El archivo .docx no es un documento Word válido.");
    }
    return { nombre, tipo: "documento", mimeType: MIME_DOCX, datosBase64: bytesABase64(bytes) };
  }
  return prepararTexto(archivo, nombre);
}
