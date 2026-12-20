import { describe, expect, it } from "vitest";
import { leerJsonAcotado } from "./cuerpo-acotado";

const URL = "http://localhost/x";

describe("leerJsonAcotado", () => {
  it("lee un JSON dentro del tope", async () => {
    expect(await leerJsonAcotado(new Request(URL, { method: "POST", body: '{"a":1}' }), 100)).toEqual({ ok: true, body: { a: 1 } });
  });

  it("rechaza con 413 por el largo declarado o por lo leído", async () => {
    const declarado = new Request(URL, { method: "POST", headers: { "content-length": "101" }, body: "{}" });
    expect(await leerJsonAcotado(declarado, 100)).toEqual({ ok: false, status: 413 });
    const leido = new Request(URL, { method: "POST", body: JSON.stringify({ a: "x".repeat(200) }) });
    expect(await leerJsonAcotado(leido, 100)).toEqual({ ok: false, status: 413 });
  });

  it("rechaza con 400 un JSON roto o un cuerpo vacío", async () => {
    expect(await leerJsonAcotado(new Request(URL, { method: "POST", body: "{" }), 100)).toEqual({ ok: false, status: 400 });
    expect(await leerJsonAcotado(new Request(URL, { method: "POST" }), 100)).toEqual({ ok: false, status: 400 });
  });

  it("corta con 408 un cuerpo que no termina de llegar", async () => {
    const lento = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode("{"));
      },
    });
    const req = new Request(URL, { method: "POST", body: lento, duplex: "half" } as RequestInit);
    expect(await leerJsonAcotado(req, 100, 50)).toEqual({ ok: false, status: 408 });
  });
});
