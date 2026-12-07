import { describe, expect, it } from "vitest";
import { leerRespuestaChat, puedeValorarRespuesta } from "./flujo-chat";

function cuerpoDe(lineas: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const linea of lineas) controller.enqueue(encoder.encode(`${linea}\n`));
      controller.close();
    },
  });
}

describe("respuesta del chat", () => {
  it("sin terminal explícito la respuesta queda cortada", async () => {
    const texto: string[] = [];
    const fin = await leerRespuestaChat(cuerpoDe(['{"tipo":"trozo","texto":"hola"}']), (trozo) => texto.push(trozo));
    expect(texto).toEqual(["hola"]);
    expect(fin).toEqual({ tipo: "fin", estado: "cortado" });
  });

  it("un error a mitad es un solo terminal error", async () => {
    const fin = await leerRespuestaChat(
      cuerpoDe(['{"tipo":"trozo","texto":"a"}', '{"tipo":"fin","estado":"error"}']),
      () => {},
    );
    expect(fin).toEqual({ tipo: "fin", estado: "error" });
  });

  it("una burbuja cortada no se puede valorar", () => {
    expect(puedeValorarRespuesta(true, "11111111-1111-4111-8111-111111111111")).toBe(false);
    expect(puedeValorarRespuesta(false, "11111111-1111-4111-8111-111111111111")).toBe(true);
    expect(puedeValorarRespuesta(undefined, undefined)).toBe(false);
  });
});
