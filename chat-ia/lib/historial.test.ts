import { describe, expect, it } from "vitest";
import { armarHistorial } from "./historial";

describe("armarHistorial", () => {
  it("con 11 intercambios usa solo el tramo reciente y el mensaje nuevo", () => {
    const previos = Array.from({ length: 22 }, (_, i) => ({
      rol: (21 - i) % 2 === 0 ? "user" : "assistant",
      texto_anonimizado: `t${21 - i}`,
    }));
    const historial = armarHistorial(previos, "pregunta 12", false);
    expect(historial.at(-1)).toEqual({ role: "user", content: "pregunta 12" });
    expect(historial).toHaveLength(20);
    expect(historial[0]?.content).toBe("t3");
  });

  it("un reintento sin historial conserva la pregunta nueva", () => {
    expect(armarHistorial([], "Pregunta nueva", false)).toEqual([
      { role: "user", content: "Pregunta nueva" },
    ]);
  });

  it("regenerar sin turnos guardados no inventa la pregunta anterior", () => {
    expect(armarHistorial([], "Pregunta nueva", true)).toEqual([]);
  });

  it("regenerar no repite la pregunta ni deja la respuesta anterior", () => {
    const previos = [
      { rol: "assistant", texto_anonimizado: "respuesta" },
      { rol: "user", texto_anonimizado: "pregunta" },
    ];
    const historial = armarHistorial(previos, "pregunta", true);
    expect(historial).toEqual([{ role: "user", content: "pregunta" }]);
  });
});
