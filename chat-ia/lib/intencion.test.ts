import { describe, expect, it } from "vitest";
import { canalPedido, PALABRA_QUIZ, pideFoto, pidePracticaGuiada, pideQuiz } from "./intencion";
import { casos } from "./intencion-casos.json";

// La misma tabla la corre el servidor Python (material/tareas/comprobar_intencion.py).
describe("intención del pedido (casos compartidos con Python)", () => {
  it("tiene positivos y negativos de cada canal", () => {
    expect(casos.length).toBeGreaterThanOrEqual(30);
    for (const canal of ["quiz", "foto", "guiada", null]) expect(casos.some((c) => c.canal === canal)).toBe(true);
  });

  it.each(casos.map((c) => [c.texto.slice(0, 70), c.canal, c.texto] as const))(
    "%s → %s",
    (_corto, canal, texto) => expect(canalPedido(texto)).toBe(canal),
  );
});

describe("una mención no es un pedido", () => {
  it("«final», «examen», «foto» y «paso a paso» solos no abren nada", () => {
    for (const texto of ["final", "el examen", "la foto", "paso a paso"]) {
      expect(pideQuiz(texto) || pideFoto(texto) || pidePracticaGuiada(texto)).toBe(false);
    }
  });

  it("la palabra de quiz sigue reconociéndose como mención", () => {
    expect(PALABRA_QUIZ.test("En clase mencionaron la palabra examen")).toBe(true);
    expect(pideQuiz("En clase mencionaron la palabra examen")).toBe(false);
  });

  it("un texto largo que pide revisión no abre el quiz aunque diga «exámenes»", () => {
    const largo = `Revisa mi párrafo: ${"Leer ayuda a aprobar los exámenes. ".repeat(8)}`;
    expect(pideQuiz(largo)).toBe(false);
  });
});
