import { decodificarConRespaldo, esHeic } from "@/lib/heic";

const LADO = 2200;

// El navegador pasa toda imagen a JPEG antes de enviarla: el servidor solo recibe JPEG.
export const TIPOS_FOTO =
  "image/jpeg,image/png,image/webp,image/heic,image/heif,application/pdf,.jpg,.jpeg,.png,.webp,.heic,.heif,.pdf";
export const TIPOS_FOTO_AVISO = "Elige una imagen (JPEG, PNG, WebP o HEIC), o un PDF de una página.";

export function esImagen(archivo: { type: string; name: string }): boolean {
  return ["image/jpeg", "image/png", "image/webp"].includes(archivo.type) || /\.(jpe?g|png|webp)$/i.test(archivo.name) || esHeic(archivo);
}

function medidas(ancho: number, alto: number) {
  const escala = Math.min(1, LADO / Math.max(ancho, alto));
  return { ancho: Math.max(1, Math.round(ancho * escala)), alto: Math.max(1, Math.round(alto * escala)) };
}

async function pdfEnLienzo(archivo: File, lienzo: HTMLCanvasElement) {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
  const tarea = pdfjs.getDocument({
    data: await archivo.arrayBuffer(), enableXfa: false, isOffscreenCanvasSupported: false,
    disableWorkerRendering: true,
  });
  try {
    const pdf = await tarea.promise;
    if (pdf.numPages !== 1) throw new Error("El PDF debe tener una sola página.");
    const pagina = await pdf.getPage(1);
    const original = pagina.getViewport({ scale: 1 });
    const viewport = pagina.getViewport({ scale: LADO / Math.max(original.width, original.height) });
    lienzo.width = Math.ceil(viewport.width);
    lienzo.height = Math.ceil(viewport.height);
    await pagina.render({ canvas: lienzo, viewport, background: "#fff" }).promise;
  } finally {
    await tarea.destroy();
  }
}

export async function prepararFoto(archivo: File): Promise<Blob> {
  if (archivo.size === 0 || archivo.size > 20 * 1024 * 1024) throw new Error("El archivo debe pesar entre 1 byte y 20 MB.");
  const lienzo = document.createElement("canvas");
  if (archivo.type === "application/pdf" || /\.pdf$/i.test(archivo.name)) {
    await pdfEnLienzo(archivo, lienzo);
  } else if (esImagen(archivo)) {
    const imagen = await decodificarConRespaldo(archivo);
    try {
      const { ancho, alto } = medidas(imagen.width, imagen.height);
      lienzo.width = ancho;
      lienzo.height = alto;
      const ctx = lienzo.getContext("2d");
      if (!ctx) throw new Error("El navegador no pudo preparar la imagen.");
      // Un PNG puede tener fondo transparente: al pasar a JPEG saldría negro y no se leería.
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, ancho, alto);
      ctx.drawImage(imagen, 0, 0, ancho, alto);
    } finally {
      imagen.close();
    }
  } else {
    throw new Error(TIPOS_FOTO_AVISO);
  }
  for (const calidad of [.86, .72, .56, .40]) {
    const comprimida = await new Promise<Blob | null>((ok) => lienzo.toBlob(ok, "image/jpeg", calidad));
    if (comprimida && comprimida.size <= 620_000) return comprimida;
  }
  throw new Error("La página sigue pesando demasiado. Prueba con otra imagen.");
}
