import { describe, expect, it } from "vitest";
import { armarPractica, type FilaEvento } from "./practica-panel";

let n = 0;
function ev(p: Partial<FilaEvento>): FilaEvento {
  n += 1;
  return {
    practica_id: "p1", alumno: "a@alum.up.edu.pe", de_demo: false, tema: "sujeto", terminado: false,
    creado: `2026-12-04T10:00:${String(n).padStart(2, "0")}Z`, fase: "principal", caso: 0, accion: "responder",
    rama: null, nivel: 0, resultado: null, revelo: false, clasificador: null, texto: null, ms: 1000, ...p,
  };
}

describe("armarPractica", () => {
  it("cuenta resultados, niveles de ayuda y ayuda sin intento por tema", () => {
    const filas = [
      ev({ accion: "iniciar", rama: "inicio" }),
      ev({ accion: "ayuda", rama: "ayuda", nivel: 1 }),
      ev({ accion: "ayuda", rama: "ayuda_bloqueada", nivel: 2 }),
      ev({ rama: "completa", nivel: 2, resultado: "construida", clasificador: "llm" }),
      ev({ fase: "comprobacion", rama: "completa", resultado: "comprobada", clasificador: "llm" }),
      ev({ practica_id: "p2", alumno: "b@alum.up.edu.pe", terminado: true, accion: "ayuda", rama: "ultimo_recurso", nivel: 4 }),
      ev({ practica_id: "p2", alumno: "b@alum.up.edu.pe", terminado: true, rama: "completa", nivel: 4, resultado: "con_material", clasificador: "palabras" }),
      ev({ practica_id: "p3", de_demo: true, tema: "coma" }),
    ];
    const panel = armarPractica(filas);
    expect(panel.practicas).toBe(2);
    expect(panel.terminadas).toBe(1);
    expect(panel.alumnos).toBe(2);
    expect(panel.respuestas).toBe(3);
    expect(panel.porClasificador).toEqual({ llm: 2, palabras: 1 });
    const sujeto = panel.temas[0];
    expect(sujeto.nombre).toBe("Sujeto");
    expect(sujeto).toMatchObject({ practicas: 2, terminadas: 1, alumnos: 2, comprobadas: 1, resueltas: 2, conMaterial: 1, ayudaSinIntento: 1, ultimoRecurso: 1 });
    // Niveles por pregunta resuelta: 2 (construida), 0 (comprobada sin ayuda), 4 (con material).
    expect(sujeto.nivelMedio).toBeCloseTo(2);
    expect(panel.alumnosAyuda.map((a) => a.alumno)).toEqual(["a@alum.up.edu.pe", "b@alum.up.edu.pe"]);
    expect(armarPractica(filas, { incluirDemo: true }).temas.map((t) => t.id)).toContain("coma");
  });

  it("reporta revelaciones antes de tiempo", () => {
    expect(armarPractica([ev({ revelo: true })]).revelaciones).toBe(1);
  });
});
