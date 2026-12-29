import { describe, expect, it } from "vitest";
import { paginasDeTema, SIN_TEMA, TEMAS, temaDePagina, temaDePaginas, temaPorId } from "./temas";

describe("paginasDeTema", () => {
  it("muestra el rango de páginas impresas y conserva las del PDF en TEMAS", () => {
    const estructura = temaPorId("estructura")!;
    const acentuacion = temaPorId("acentuacion")!;
    const repaso = temaPorId("repaso")!;

    expect(paginasDeTema(estructura)).toBe("pp. 1–7");
    expect(paginasDeTema(acentuacion)).toBe("pp. 8–15");
    expect(paginasDeTema(repaso)).toBe("pp. 141–152");
    expect(paginasDeTema({ ...acentuacion, desde: 14, hasta: 14 })).toBe("p. 10");
    expect(paginasDeTema(SIN_TEMA)).toBe("");

    // Todos los temas del curso tienen rango impreso válido.
    for (const tema of TEMAS) {
      expect(paginasDeTema(tema), tema.id).toMatch(/^pp?\. \d+(?:–\d+)?$/);
    }

    // Por dentro, el panel sigue ubicando temas con páginas del PDF.
    expect(temaDePagina(7)?.id).toBe("estructura");
    expect(temaDePagina(14)?.id).toBe("acentuacion");
    expect(temaDePagina(145)?.id).toBe("repaso");
    expect(temaDePaginas([14, 15, 81])?.id).toBe("acentuacion");
  });
});
