import { describe, expect, it, vi } from "vitest";
import { cupoUnico } from "./cupo";

function cuerpoAbierto() {
  let controlador!: ReadableStreamDefaultController<Uint8Array>;
  const cuerpo = new ReadableStream<Uint8Array>({ start: (c) => { controlador = c; } });
  return { respuesta: new Response(cuerpo, { status: 200, headers: { "x-sesion-id": "s1" } }), controlador };
}

describe("cupoUnico", () => {
  it("sin retener, el finally lo suelta una sola vez", () => {
    const soltar = vi.fn();
    const cupo = cupoUnico(soltar);
    cupo.soltarSiLibre();
    cupo.soltarSiLibre();
    expect(soltar).toHaveBeenCalledTimes(1);
  });

  it("retenido, lo suelta el cuerpo al terminar y no el finally", async () => {
    const soltar = vi.fn();
    const cupo = cupoUnico(soltar);
    const { respuesta, controlador } = cuerpoAbierto();
    const envuelta = cupo.retener(respuesta);
    cupo.soltarSiLibre();
    expect(soltar).not.toHaveBeenCalled();
    expect(envuelta.headers.get("x-sesion-id")).toBe("s1");
    controlador.enqueue(new TextEncoder().encode("hola"));
    controlador.close();
    expect(await envuelta.text()).toBe("hola");
    expect(soltar).toHaveBeenCalledTimes(1);
  });

  it("retenido, lo suelta una vez si el cuerpo falla", async () => {
    const soltar = vi.fn();
    const cupo = cupoUnico(soltar);
    const { respuesta, controlador } = cuerpoAbierto();
    const envuelta = cupo.retener(respuesta);
    controlador.error(new Error("corte"));
    await expect(envuelta.text()).rejects.toThrow();
    cupo.soltarSiLibre();
    expect(soltar).toHaveBeenCalledTimes(1);
  });

  it("retenido, lo suelta una vez si se cancela el cuerpo", async () => {
    const soltar = vi.fn();
    const cupo = cupoUnico(soltar);
    const { respuesta } = cuerpoAbierto();
    const envuelta = cupo.retener(respuesta);
    await envuelta.body!.cancel();
    await new Promise((r) => setTimeout(r, 0));
    cupo.soltarSiLibre();
    expect(soltar).toHaveBeenCalledTimes(1);
  });

  it("una respuesta sin cuerpo no lo retiene", () => {
    const soltar = vi.fn();
    const cupo = cupoUnico(soltar);
    cupo.retener(new Response(null, { status: 499 }));
    cupo.soltarSiLibre();
    expect(soltar).toHaveBeenCalledTimes(1);
  });
});
