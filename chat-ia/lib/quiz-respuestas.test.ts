import { describe, expect, it } from "vitest";
import { etiquetaOpcion, placeholderCampo } from "@/components/RespuestaQuiz";
import type { EstadoQuiz, ItemQuiz } from "./quiz-practico";
import { guardarRespuestas, leerRespuestas } from "./quiz-respuestas";

const id = "00000000-0000-4000-8000-000000000001";

describe("respuestas canónicas del quiz", () => {
  it("guarda el texto anonimizado y recupera el que confirmó el alumno", () => {
    process.env.QUIZ_CLAVE_RESPUESTAS = "clave-de-prueba-quiz";
    const confirmadas = { i1: { "0": "soy Ana y mi correo es ana@up.edu.pe" } };
    const guardado = guardarRespuestas(id, confirmadas);
    expect(guardado.respuestas.i1["0"]).toContain("[correo]");
    expect(guardado.respuestas.i1["0"]).not.toContain("ana@up.edu.pe");
    const leidas = leerRespuestas(id, { respuestas: guardado.respuestas, textoCifrado: guardado.textoCifrado } as EstadoQuiz);
    expect(leidas).toEqual(confirmadas);
  });
});

describe("etiquetaOpcion y placeholderCampo", () => {
  const baseAdjetivos: ItemQuiz = {
    id: "item-adj",
    tema: "adjetivo",
    formato: "adjetivos",
    enunciado: "Indica a qué palabra modifica cada adjetivo.",
    texto: "  Los gatos negros duermen.  ",
    campos: [],
  };

  it("no devuelve la primera palabra cuando la opción está vacía o fuera de rango", () => {
    expect(etiquetaOpcion(baseAdjetivos, "")).toBe("");
    expect(etiquetaOpcion(baseAdjetivos, "1")).toBe("gatos (2)");
    expect(etiquetaOpcion(baseAdjetivos, "99")).toBe("99");
    expect(etiquetaOpcion(baseAdjetivos, "abc")).toBe("abc");
  });

  it("formatea límites de sintaxis y respeta bordes del texto", () => {
    const sintaxis: ItemQuiz = {
      id: "item-sin",
      tema: "sujeto",
      formato: "sintaxis",
      enunciado: "Analiza la oración.",
      texto: "Los atletas llegaron temprano.",
      campos: [],
    };
    expect(etiquetaOpcion(sintaxis, "")).toBe("");
    expect(etiquetaOpcion(sintaxis, "2 S/P")).toBe("atletas | llegaron · S/P");
    expect(etiquetaOpcion(sintaxis, "0 S/P")).toBe("0 S/P");
    expect(etiquetaOpcion(sintaxis, "ST/P")).toBe("Sujeto tácito (ST/P)");
    expect(etiquetaOpcion(sintaxis, "OU – P")).toBe("Oración unimembre (OU – P)");
  });

  it("sugiere formato con comas cuando la etiqueta pide una lista", () => {
    expect(placeholderCampo("Sustantivos encontrados (sepáralos con comas)")).toBe("Ej.: palabra 1, palabra 2");
    expect(placeholderCampo("Preposiciones y locuciones encontradas (sepáralas con comas)")).toBe("Ej.: palabra 1, palabra 2");
    expect(placeholderCampo("Error")).toBeUndefined();
  });
});
