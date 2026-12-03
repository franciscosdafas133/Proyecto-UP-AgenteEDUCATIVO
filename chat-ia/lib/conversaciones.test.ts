import { describe, expect, it } from "vitest";
import { leerConversaciones } from "./conversaciones";

const sana = {
  id: "c1",
  title: "Tilde",
  updatedAt: 1,
  messages: [{ id: "m1", role: "user", content: "hola", createdAt: 1 }],
};

describe("leerConversaciones", () => {
  it("conserva la conversación sana si otra trae un mensaje nulo", () => {
    const raw = JSON.stringify([sana, { ...sana, id: "c2", messages: [null] }]);
    expect(leerConversaciones(raw).map((c) => c.id)).toEqual(["c1"]);
  });

  it("rechaza un mensaje sin id", () => {
    const rota = { ...sana, messages: [{ role: "user", content: "hola", createdAt: 1 }] };
    expect(leerConversaciones(JSON.stringify([rota]))).toEqual([]);
  });

  it("descarta interrumpido de texto y una sesión que no es texto", () => {
    const rara = {
      ...sana,
      sesionId: { fake: true },
      messages: [{ ...sana.messages[0], interrumpido: "false" }],
    };
    expect(leerConversaciones(JSON.stringify([sana, rara])).map((c) => c.id)).toEqual(["c1"]);
  });
});
