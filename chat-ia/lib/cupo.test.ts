import { afterEach, describe, expect, it, vi } from "vitest";
import { conTurno, cupoUnico } from "./cupo";
import { crearSemaforo } from "./semaforo";
import { pedirConEspera } from "./semaforo-cliente";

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

describe("conTurno", () => {
  const cola = crearSemaforo("prueba-con-turno", () => 1);
  const ok = async () => Response.json({ vista: "ñandú" }, { status: 201, headers: { "x-dato": "1" } });
  const pedido = (cabeceras: HeadersInit = {}, signal?: AbortSignal) => new Request("http://localhost/api/x", { headers: cabeceras, signal });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
    expect([cola.enCurso(), cola.enCola()]).toEqual([0, 0]);
  });

  // El navegador de un lado y la ruta del otro, unidos por un fetch de mentira.
  function pedirPorLaCola(atender: () => Promise<Response>, salidas = {}) {
    const puestos: (number | null)[] = [];
    vi.stubGlobal("fetch", (_: string, opciones: RequestInit) => conTurno(pedido(opciones.headers), cola.pedir()!, atender, salidas));
    return { puestos, respuesta: pedirConEspera("/api/x", { headers: { "x-otra": "1" } }, (n) => puestos.push(n)) };
  }

  it("con lugar responde como siempre, sin línea de espera", async () => {
    const { puestos, respuesta } = pedirPorLaCola(ok);
    const res = await respuesta;
    expect([res.status, res.headers.get("x-espera"), await res.json()]).toEqual([201, null, { vista: "ñandú" }]);
    expect(puestos).toEqual([]);
  });

  it("sin lugar dice el puesto y luego entrega el mismo estado, cabeceras y cuerpo", async () => {
    const ocupa = cola.pedir()!;
    const { puestos, respuesta } = pedirPorLaCola(ok);
    await vi.waitFor(() => expect(puestos).toEqual([0]));
    ocupa.soltar();
    const res = await respuesta;
    expect([res.status, res.headers.get("x-dato"), await res.json()]).toEqual([201, "1", { vista: "ñandú" }]);
    expect(puestos).toEqual([0, null]);
  });

  it("actualiza el puesto cuando la cola avanza", async () => {
    const [ocupa, antes] = [cola.pedir()!, cola.pedir()!];
    const { puestos, respuesta } = pedirPorLaCola(ok);
    await vi.waitFor(() => expect(puestos).toEqual([1]));
    ocupa.soltar();
    await vi.waitFor(() => expect(puestos).toEqual([1, 0]), 3000);
    antes.soltar();
    await (await respuesta).text();
  });

  it("quien no pide ver la cola espera y recibe la respuesta de siempre", async () => {
    const ocupa = cola.pedir()!;
    const respuesta = conTurno(pedido(), cola.pedir()!, ok);
    ocupa.soltar();
    expect((await respuesta).status).toBe(201);
  });

  it("si vence la espera responde lo que diga la ruta, sin atender", async () => {
    vi.stubEnv("PLUMA_ESPERA_CUPO_MS", "20");
    const ocupa = cola.pedir()!;
    const atender = vi.fn(ok);
    const { respuesta } = pedirPorLaCola(atender, { ocupada: () => Response.json({ error: "llena" }, { status: 429 }) });
    const res = await respuesta;
    expect([res.status, await res.json()]).toEqual([429, { error: "llena" }]);
    expect(atender).not.toHaveBeenCalled();
    ocupa.soltar();
  });

  it("un error al atender sale con la respuesta de la ruta, haya esperado o no", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const falla = async () => { throw new Error("motor"); };
    const fallo = () => Response.json({ error: "reintenta" }, { status: 502 });
    expect((await pedirPorLaCola(falla, { fallo }).respuesta).status).toBe(502);
    let ocupa = cola.pedir()!;
    const conRespuesta = pedirPorLaCola(falla, { fallo }).respuesta;
    ocupa.soltar();
    expect(await (await conRespuesta).json()).toEqual({ error: "reintenta" });
    ocupa = cola.pedir()!;
    const sinRespuesta = pedirPorLaCola(falla).respuesta;
    ocupa.soltar();
    expect((await sinRespuesta).status).toBe(500);
  });

  it("si cierra la página deja la cola; si ya lo atendían, suelta el lugar al terminar", async () => {
    let ocupa = cola.pedir()!;
    const atender = vi.fn(ok);
    const enCola = await conTurno(pedido({ "x-espera": "1" }), cola.pedir()!, atender);
    await enCola.body!.cancel();
    expect(cola.enCola()).toBe(0);
    ocupa.soltar();
    expect(atender).not.toHaveBeenCalled();

    ocupa = cola.pedir()!;
    let terminar!: (r: Response) => void;
    const atendido = await conTurno(pedido({ "x-espera": "1" }), cola.pedir()!, () => new Promise((r) => { terminar = r; }));
    ocupa.soltar();
    await vi.waitFor(() => expect(terminar).toBeDefined());
    await atendido.body!.cancel();
    expect(cola.enCurso()).toBe(1);
    terminar(await ok());
    await vi.waitFor(() => expect(cola.enCurso()).toBe(0));
  });

  it("si la conexión se corta en la cola, el navegador recibe un error claro", async () => {
    vi.stubGlobal("fetch", async () => new Response('{"tipo":"espera","delante":0}\n', { headers: { "x-espera": "1" } }));
    await expect(pedirConEspera("/api/x", {}, () => {})).rejects.toThrow(/se cortó mientras esperabas/);
  });
});
