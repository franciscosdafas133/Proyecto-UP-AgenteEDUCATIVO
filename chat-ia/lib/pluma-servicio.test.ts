import { describe, expect, it } from "vitest";
import { decodificarFlujo, leerEvento } from "./pluma-servicio";

function flujoDe(lineas: string[]) {
  const encoder = new TextEncoder();
  const origen = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const linea of lineas) controller.enqueue(encoder.encode(`${linea}\n`));
      controller.close();
    },
  });
  return decodificarFlujo(origen);
}

async function drenar(cuerpo: ReadableStream<Uint8Array>) {
  const lector = cuerpo.getReader();
  const decoder = new TextDecoder();
  let texto = "";
  while (true) {
    const { done, value } = await lector.read();
    if (done) break;
    texto += decoder.decode(value);
  }
  return texto;
}

describe("flujo NDJSON", () => {
  it("lee un trozo y el cierre explícito", () => {
    expect(leerEvento('{"tipo":"trozo","texto":"hola"}')).toEqual({ tipo: "trozo", texto: "hola" });
    const fin = leerEvento('{"tipo":"fin","estado":"ok","texto":"hola","pasajes":[]}');
    expect(fin).toMatchObject({ tipo: "fin", estado: "ok", texto: "hola" });
  });

  it("ignora una línea vacía", () => {
    expect(leerEvento("  ")).toBeNull();
  });

  it("un EOF sin finishReason queda cortado y no ok", async () => {
    const { cuerpo, fin } = flujoDe(['{"tipo":"trozo","texto":"hola"}']);
    expect(await drenar(cuerpo)).toBe("hola");
    expect(await fin).toEqual({ tipo: "fin", estado: "cortado" });
  });

  it("un error a mitad deja un solo terminal error", async () => {
    const { cuerpo, fin } = flujoDe([
      '{"tipo":"trozo","texto":"hola"}',
      '{"tipo":"fin","estado":"error"}',
      '{"tipo":"fin","estado":"ok","texto":"otra"}',
    ]);
    expect(await drenar(cuerpo)).toBe("hola");
    expect(await fin).toEqual({ tipo: "fin", estado: "error" });
  });
});
