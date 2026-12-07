import { describe, expect, it } from "vitest";
import type { EstadoQuiz } from "./quiz-practico";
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
