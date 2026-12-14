import { describe, expect, it } from "vitest";
import { esImagen, TIPOS_FOTO } from "@/lib/preparar-foto";

describe("esImagen", () => {
  it("acepta JPEG y PNG por tipo o por extensión", () => {
    expect(esImagen({ type: "image/png", name: "pagina" })).toBe(true);
    expect(esImagen({ type: "", name: "Captura.PNG" })).toBe(true);
    expect(esImagen({ type: "image/jpeg", name: "foto" })).toBe(true);
  });

  it("acepta fotos HEIC del iPhone/Mac y WebP", () => {
    expect(esImagen({ type: "image/heic", name: "IMG_0001.HEIC" })).toBe(true);
    expect(esImagen({ type: "", name: "foto.heif" })).toBe(true);
    expect(esImagen({ type: "image/webp", name: "a.webp" })).toBe(true);
    expect(TIPOS_FOTO).toContain(".heic");
    expect(TIPOS_FOTO).toContain("image/heic");
  });

  it("rechaza otros formatos", () => {
    expect(esImagen({ type: "image/gif", name: "a.gif" })).toBe(false);
    expect(esImagen({ type: "application/pdf", name: "a.pdf" })).toBe(false);
  });

  it("el selector de archivos ofrece PNG", () => {
    expect(TIPOS_FOTO).toContain("image/png");
  });
});
