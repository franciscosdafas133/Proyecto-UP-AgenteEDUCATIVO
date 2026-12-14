// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  clasificarArchivo,
  formatearTamano,
  MAX_BYTES_DOCX,
  MAX_TAMANO_ARCHIVO,
  MAX_TEXTO_ADJUNTO,
  MIME_DOCX,
  prepararAdjunto,
  validarArchivoCliente,
} from "./preparar-adjunto";

const getDocument = vi.fn();

vi.mock("pdfjs-dist", () => ({
  GlobalWorkerOptions: { workerSrc: "" },
  getDocument: (...args: unknown[]) => getDocument(...args),
}));

afterEach(() => {
  getDocument.mockReset();
  vi.restoreAllMocks();
});

describe("utilidades de adjuntos", () => {
  it("clasifica archivos comunes correctamente", () => {
    expect(clasificarArchivo({ type: "image/webp", name: "foto.webp" })).toBe("imagen");
    expect(clasificarArchivo({ type: "", name: "captura.PNG" })).toBe("imagen");
    expect(clasificarArchivo({ type: "application/pdf", name: "doc.pdf" })).toBe("pdf");
    expect(clasificarArchivo({ type: MIME_DOCX, name: "ensayo.docx" })).toBe("documento");
    expect(clasificarArchivo({ type: "text/markdown", name: "notas.md" })).toBe("texto");
    expect(clasificarArchivo({ type: "image/svg+xml", name: "icono.svg" })).toBe("texto");
  });

  it("formatea tamaños de forma legible", () => {
    expect(formatearTamano(512)).toBe("512 B");
    expect(formatearTamano(2048)).toBe("2.0 KB");
    expect(formatearTamano(42 * 1024)).toBe("42 KB");
    expect(formatearTamano(2.5 * 1024 * 1024)).toBe("2.5 MB");
  });

  it("valida límites de tamaño y formatos heredados", () => {
    expect(validarArchivoCliente({ size: 0, type: "text/plain", name: "a.txt" })).toMatch(/vacío/);
    expect(validarArchivoCliente({ size: MAX_TAMANO_ARCHIVO + 1, type: "image/jpeg", name: "a.jpg" })).toMatch(/20 MB/);
    expect(validarArchivoCliente({ size: 1000, type: "application/msword", name: "viejo.doc" })).toMatch(/\.docx/);
    expect(validarArchivoCliente({ size: MAX_BYTES_DOCX + 1, type: MIME_DOCX, name: "grande.docx" })).toMatch(/2,5 MB/);
    expect(validarArchivoCliente({ size: 1024, type: "text/csv", name: "datos.csv" })).toBeNull();
  });
});

describe("prepararAdjunto", () => {
  it("lee archivos de texto/markdown/csv, limpia caracteres de control y recorta al límite", async () => {
    const largo = "Hola\u200B mundo.\r\n\r\n\r\n" + "a".repeat(MAX_TEXTO_ADJUNTO + 500);
    const archivo = new File([largo], "apuntes.md", { type: "text/markdown" });
    const res = await prepararAdjunto(archivo);
    expect(res.tipo).toBe("texto");
    expect(res.nombre).toBe("apuntes.md");
    if (res.tipo === "texto") {
      expect(res.texto).not.toContain("\u200B");
      expect(res.texto.length).toBeLessThanOrEqual(MAX_TEXTO_ADJUNTO);
      expect(res.texto.startsWith("Hola mundo.\n\na")).toBe(true);
    }
  });

  it("acepta un archivo sin extensión conocida si es UTF-8 legible y rechaza binarios", async () => {
    const legible = new File(["Oración simple con sujeto y predicado."], "borrador.custom", { type: "" });
    const ok = await prepararAdjunto(legible);
    expect(ok).toEqual({
      nombre: "borrador.custom",
      tipo: "texto",
      texto: "Oración simple con sujeto y predicado.",
    });

    const binario = new File([new Uint8Array([0x7f, 0x45, 0x4c, 0x46, 0x00, 0x01, 0xff])], "programa.exe", {
      type: "application/octet-stream",
    });
    await expect(prepararAdjunto(binario)).rejects.toThrow(/No se puede leer este formato/);
  });

  it("codifica .docx en base64 para extracción en el servidor y rechaza .docx corrupto", async () => {
    const bytes = new Uint8Array(24);
    bytes.set([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00, 0x06, 0x00], 0);
    const docx = new File([bytes], "ensayo.docx", { type: MIME_DOCX });
    const res = await prepararAdjunto(docx);
    expect(res.tipo).toBe("documento");
    if (res.tipo === "documento") {
      expect(res.nombre).toBe("ensayo.docx");
      expect(res.mimeType).toBe(MIME_DOCX);
      expect(res.datosBase64.startsWith("UEsDBBQABgA")).toBe(true);
    }

    const corrupto = new File([new Uint8Array([0x00, 0x01, 0x02])], "roto.docx", { type: MIME_DOCX });
    await expect(prepararAdjunto(corrupto)).rejects.toThrow(/documento Word válido/);
  });

  it("extrae texto de un PDF de varias páginas cuando tiene texto seleccionable", async () => {
    const destroy = vi.fn().mockResolvedValue(undefined);
    getDocument.mockReturnValue({
      promise: Promise.resolve({
        numPages: 2,
        getPage: async (n: number) => ({
          getTextContent: async () => ({
            items: [
              { str: `Contenido de la página ${n} con suficiente texto para superar el umbral.`, hasEOL: true },
            ],
          }),
        }),
      }),
      destroy,
    });

    const pdf = new File(["%PDF-1.7"], "lectura.pdf", { type: "application/pdf" });
    const res = await prepararAdjunto(pdf);
    expect(res.tipo).toBe("pdf");
    if (res.tipo === "pdf") {
      expect(res.paginas).toBe(2);
      expect(res.texto).toContain("--- Página 1 ---");
      expect(res.texto).toContain("--- Página 2 ---");
      expect(res.imagenes).toBeUndefined();
    }
    expect(destroy).toHaveBeenCalledTimes(1);
  });

  it("renderiza hasta 3 páginas como JPEG cuando un PDF escaneado no tiene texto seleccionable", async () => {
    const destroy = vi.fn().mockResolvedValue(undefined);
    const render = vi.fn(() => ({ promise: Promise.resolve() }));
    getDocument.mockReturnValue({
      promise: Promise.resolve({
        numPages: 4,
        getPage: async () => ({
          getTextContent: async () => ({ items: [] }),
          getViewport: ({ scale }: { scale: number }) => ({ width: 800 * scale, height: 1000 * scale }),
          render,
        }),
      }),
      destroy,
    });
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((cb) => {
      cb(new Blob([new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10])], { type: "image/jpeg" }));
    });

    const pdf = new File(["%PDF-1.7"], "escaneado.pdf", { type: "application/pdf" });
    const res = await prepararAdjunto(pdf);
    expect(res.tipo).toBe("pdf");
    if (res.tipo === "pdf") {
      expect(res.paginas).toBe(4);
      expect(res.texto).toBeUndefined();
      expect(res.imagenes).toHaveLength(3);
      expect(res.imagenes?.[0].mimeType).toBe("image/jpeg");
      expect(res.imagenes?.[0].datosBase64).toBe("/9j/4AAQ");
    }
    expect(render).toHaveBeenCalledTimes(3);
    expect(destroy).toHaveBeenCalledTimes(1);
  });
});
