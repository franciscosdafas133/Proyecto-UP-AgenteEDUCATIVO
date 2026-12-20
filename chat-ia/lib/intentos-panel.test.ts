import { describe, expect, it } from "vitest";
import { resumirIntentos } from "./intentos-panel";

describe("resumirIntentos", () => {
  it("suma la semana por tipo en un orden fijo", () => {
    expect(resumirIntentos([
      { dia: "2026-12-18", tipo: "filtro_salida", total: 1 },
      { dia: "2026-12-18", tipo: "detector", total: 2 },
      { dia: "2026-12-19", tipo: "detector", total: 3 },
      { dia: "2026-12-19", tipo: "tamano", total: 1 },
    ])).toBe("Intentos bloqueados esta semana: 7 (detector 5, filtro 1, tamaño 1)");
  });

  it("sin datos no muestra nada", () => {
    expect(resumirIntentos([])).toBeNull();
    expect(resumirIntentos(null)).toBeNull();
    expect(resumirIntentos([{ dia: "2026-12-19", tipo: "cupo", total: 0 }])).toBeNull();
  });
});
