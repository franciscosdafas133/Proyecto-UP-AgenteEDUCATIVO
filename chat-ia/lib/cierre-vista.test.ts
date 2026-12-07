import { describe, expect, it } from "vitest";
import { alCambiarConversacion } from "./cierre-vista";

const INTENTO = "6f1c3c2e-9a4b-4d2e-8c11-0a0b1c2d3e4f";

describe("cambiar de conversación", () => {
  it("cierra el quiz abierto y conserva el id del intento", () => {
    const quiz = { id: INTENTO, pedido: "acentuación", clave: 4 };
    const cierre = alCambiarConversacion({ quiz, practica: { id: "coma" } });
    expect(cierre.quiz).toBeNull();
    expect(cierre.practica).toBeNull();
    expect(cierre.guardarIntento).toBe(true);
    expect(cierre.intentoId).toBe(INTENTO);
  });

  it("cierra la práctica sin pedir un guardado de quiz", () => {
    const cierre = alCambiarConversacion({ quiz: null, practica: "elegir" });
    expect(cierre.quiz).toBeNull();
    expect(cierre.practica).toBeNull();
    expect(cierre.guardarIntento).toBe(false);
    expect(cierre.intentoId).toBeNull();
  });
});
