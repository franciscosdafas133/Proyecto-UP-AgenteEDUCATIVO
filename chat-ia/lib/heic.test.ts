import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const heicTo = vi.fn();
const isHeic = vi.fn();
vi.mock("heic-to/csp", () => ({ heicTo, isHeic }));

import { AVISO_HEIC, decodificarConRespaldo, esHeic, mensajeDecodificacion } from "@/lib/heic";

describe("heic", () => {
  it("reconoce HEIC/HEIF por tipo o extensión", () => {
    expect(esHeic({ type: "image/heic", name: "x" })).toBe(true);
    expect(esHeic({ type: "image/heif-sequence", name: "x" })).toBe(true);
    expect(esHeic({ type: "", name: "IMG_1234.HEIC" })).toBe(true);
    expect(esHeic({ type: "image/jpeg", name: "a.jpg" })).toBe(false);
  });

  it("explica cómo convertir una HEIC que no se pudo abrir", () => {
    expect(mensajeDecodificacion({ type: "image/heic", name: "a.heic" })).toBe(AVISO_HEIC);
    expect(mensajeDecodificacion({ type: "image/jpeg", name: "a.jpg" })).toMatch(/No se pudo leer/);
  });
});

describe("decodificarConRespaldo", () => {
  const bmp = { width: 10, height: 5, close() {} };
  let crear: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    heicTo.mockReset();
    isHeic.mockReset();
    crear = vi.fn();
    vi.stubGlobal("createImageBitmap", crear);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("usa la decodificación nativa cuando el navegador puede (Safari)", async () => {
    crear.mockResolvedValue(bmp);
    const foto = new File(["x"], "IMG.HEIC", { type: "image/heic" });
    await expect(decodificarConRespaldo(foto)).resolves.toBe(bmp);
    expect(heicTo).not.toHaveBeenCalled();
  });

  it("convierte la HEIC a JPEG cuando el navegador no puede (Chrome)", async () => {
    const jpeg = new Blob(["j"], { type: "image/jpeg" });
    crear.mockRejectedValueOnce(new Error("decode")).mockResolvedValueOnce(bmp);
    heicTo.mockResolvedValue(jpeg);
    const foto = new File(["x"], "IMG.HEIC", { type: "image/heic" });
    await expect(decodificarConRespaldo(foto)).resolves.toBe(bmp);
    expect(heicTo).toHaveBeenCalledWith({ blob: foto, type: "image/jpeg", quality: 0.92 });
    expect(crear).toHaveBeenLastCalledWith(jpeg);
  });

  it("detecta HEIC por contenido aunque no tenga extensión", async () => {
    crear.mockRejectedValueOnce(new Error("decode")).mockResolvedValueOnce(bmp);
    isHeic.mockResolvedValue(true);
    heicTo.mockResolvedValue(new Blob(["j"]));
    await expect(decodificarConRespaldo(new File(["x"], "foto", { type: "" }))).resolves.toBe(bmp);
  });

  it("da un aviso claro si la conversión falla", async () => {
    crear.mockRejectedValue(new Error("decode"));
    heicTo.mockRejectedValue("libheif error");
    await expect(decodificarConRespaldo(new File(["x"], "a.heic", { type: "image/heic" }))).rejects.toThrow(AVISO_HEIC);
  });

  it("no intenta convertir imágenes que no son HEIC", async () => {
    crear.mockRejectedValue(new Error("decode"));
    isHeic.mockResolvedValue(false);
    await expect(decodificarConRespaldo(new File(["x"], "a.jpg", { type: "image/jpeg" }))).rejects.toThrow(/No se pudo leer/);
    expect(heicTo).not.toHaveBeenCalled();
  });
});
