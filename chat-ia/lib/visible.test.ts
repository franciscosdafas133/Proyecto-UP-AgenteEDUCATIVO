import { describe, expect, it } from "vitest";
import { textoParaAlumno } from "./visible";

describe("textoParaAlumno", () => {
  it("quita la línea «Fuente:» del cierre", () => {
    expect(textoParaAlumno("Hola, ¿qué quieres repasar?\n\nFuente: ninguna.")).toBe("Hola, ¿qué quieres repasar?");
    expect(textoParaAlumno("Es así.\n\nFuente: material del curso (p. 12, p. 14).")).toBe("Es así.");
  });

  it("no toca texto sin fuente", () => {
    expect(textoParaAlumno("La fuente de energía es el sol.")).toBe("La fuente de energía es el sol.");
  });

  it("oculta la fuente a medias mientras llega", () => {
    expect(textoParaAlumno("Pista.\n\nFue", true)).toBe("Pista.");
    expect(textoParaAlumno("Pista.\n\nFuente: mat", true)).toBe("Pista.");
  });

  it("no se traba con mucho espacio en blanco (T56)", () => {
    for (const relleno of ["\n".repeat(12_000), " ".repeat(12_000), "\t\n".repeat(6_000)]) {
      const inicio = performance.now();
      expect(textoParaAlumno(`Pista.${relleno}`, true)).toBe("Pista.");
      expect(performance.now() - inicio).toBeLessThan(100);
    }
    expect(textoParaAlumno(`Pista.${" ".repeat(300)}\n\nFuen`, true)).toBe("Pista.");
  });
});
