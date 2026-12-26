import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import calendario from "./calendario-2027-0.json";
import curso from "./curso.json";

const NOMBRE_CURSO = "Propedéutico en Lenguaje";
const VIEJO = /nivelaci[oó]n\s+en\s+lenguaje/i;
const RAIZ = path.resolve(__dirname, "..");

describe("nombre del curso", () => {
  it("curso.json usa el nombre 2027-0 y conserva sus identificadores", () => {
    expect(curso.nombre).toBe(NOMBRE_CURSO);
    expect(curso.nombre).toBe(calendario.curso);
    expect(curso.id).toBe("nivelacion-lenguaje");
    expect(curso.material).toBe("material-nivelacion-2027-0");
  });

  it("la página muestra el nombre vigente y no el antiguo", () => {
    for (const rel of ["app/layout.tsx", "components/Chat.tsx", "components/Inicio.tsx"]) {
      const texto = readFileSync(path.join(RAIZ, rel), "utf8");
      expect(texto, rel).toContain(NOMBRE_CURSO);
      expect(texto, rel).not.toMatch(VIEJO);
    }
  });
});
