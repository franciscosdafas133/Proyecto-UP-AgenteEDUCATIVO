import { describe, expect, it } from "vitest";
import { quizPorTema } from "./quiz-por-tema";

type Pregunta = { tema?: string; puntos?: number; maximo?: number; pendiente?: string; respuesta?: unknown; usa?: unknown };

function estado(preguntas: Pregunta[], extra: object = {}) {
  const ids = preguntas.map((_, i) => `p${i}`);
  return {
    entregado: true,
    respuestas: Object.fromEntries(preguntas.map((p, i) => [ids[i], "respuesta" in p ? p.respuesta : { 0: "algo" }])),
    resultados: preguntas.map(({ tema = "coma", puntos = 0, maximo = 2, pendiente }, i) =>
      ({ id: ids[i], tema, puntos, maximo, pendiente, explicacion: "" })),
    secciones: [{ titulo: "S", puntos: 1, items: preguntas.map((p, i) => ({ id: ids[i], tema: p.tema, usa: p.usa })) }],
    ...extra,
  };
}

const contar = (...estados: unknown[]) =>
  Object.fromEntries(quizPorTema(estados).map((fila) => [fila.tema.id, [fila.aciertos, fila.respuestas]]));

describe("quizPorTema", () => {
  it("suma por tema entre intentos la parte del puntaje de cada respuesta", () => {
    expect(contar(
      estado([{ puntos: 2 }, { puntos: 1.5 }, { tema: "sujeto", puntos: 2 }]),
      estado([{ puntos: 0 }]),
    )).toEqual({ coma: [1.75, 3], sujeto: [1, 1] });
  });

  it("cada respuesta suma entre 0 y 1, aunque el puntaje guardado se salga del rango", () => {
    expect(contar(estado([{ puntos: 5 }, { puntos: -1 }, { puntos: 1 }]))).toEqual({ coma: [1.5, 3] });
  });

  it("no cuenta lo pendiente, lo que quedó en blanco ni un quiz sin entregar", () => {
    expect(contar(
      estado([{ pendiente: "redaccion" }, { pendiente: "alternativas", puntos: 1 },
        { respuesta: { 0: " ", grupos: "" } }, { respuesta: {} }, { respuesta: undefined }]),
      estado([{}], { entregado: false }),
      estado([{}], { resultados: null }),
    )).toEqual({});
  });

  it("lleva una pregunta de repaso a los temas que usa y no inventa el tema si no lo dice", () => {
    expect(contar(estado([
      { tema: "repaso", puntos: 2, usa: ["coma:vocativo", "coma:incisos", "sujeto"] },
      { tema: "repaso" }, { tema: "repaso", usa: "coma" }, { tema: "repaso", usa: ["repaso", "otro"] },
    ]))).toEqual({ coma: [1, 1], sujeto: [1, 1] });
  });

  it("salta lo ilegible sin perder lo demás y acepta estados viejos", () => {
    const viejo = { respuestas: { p0: { 0: "algo" } }, resultados: [{ id: "p0", tema: "coma", puntos: 2, maximo: 2 }] };
    const roto = estado([{}, {}]);
    roto.resultados[0] = null as never;
    expect(contar(null, "x", [], {}, { resultados: [{}] }, roto, estado([{ maximo: 0 }, { tema: "sin-tema" }, { tema: "nada" }]), viejo))
      .toEqual({ coma: [1, 2] });
  });
});
