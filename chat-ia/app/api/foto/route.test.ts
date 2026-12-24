import { beforeEach, describe, expect, it, vi } from "vitest";
import { POST } from "./route";
import { VERSION_AVISO } from "@/lib/perfil";

const ID = "00000000-0000-4000-8000-000000000001";
const TEXTO = "Los árboles mejoran el aire de la ciudad.";
const CONSULTA = "¿Mi párrafo es analizante?";
const URL = "http://localhost/api/foto";
const pedirJSON = vi.fn();
let fila: { estado: string; comprobante: string } | null;
let perdioTransicion: boolean;
let cupoHora: boolean;
let cupoInstancia: boolean;
const reservas: unknown[] = [];

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args), usarServidor: () => true,
}));
vi.mock("@/lib/practica", async () => ({
  cupoPractica: (await import("@/lib/pruebas/cupo")).cupoFalso(() => cupoInstancia),
}));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) },
    from: () => cadena(() => ({ es_demo: true, consentimiento_en: "2026-12-06T00:00:00Z", consentimiento_version: VERSION_AVISO })),
    rpc: async (nombre: string, args: unknown) => {
      reservas.push([nombre, args]);
      return { data: cupoHora, error: null };
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      select: () => cadena((filtros) => fila?.comprobante === filtros.comprobante ? fila : null),
      insert: (datos: NonNullable<typeof fila>) => cadena(() => { fila = datos; return { id: ID }; }),
      update: (datos: { estado: string }) => cadena((filtros) => {
        if (perdioTransicion || !fila || fila.estado !== filtros.estado || fila.comprobante !== filtros.comprobante) return null;
        fila.estado = datos.estado;
        return { id: ID };
      }),
    }),
  }),
}));

function cadena(resolver: (filtros: Record<string, string>) => unknown) {
  const filtros: Record<string, string> = {};
  const leer = async () => ({ data: resolver(filtros), error: null });
  const consulta = {
    select: () => consulta,
    eq: (campo: string, valor: string) => { filtros[campo] = valor; return consulta; },
    limit: () => consulta,
    maybeSingle: leer,
    single: leer,
    // Como el cliente real: await sobre la cadena ejecuta la consulta.
    then: (ok: (valor: unknown) => unknown, mal: (motivo: unknown) => unknown) => leer().then(ok, mal),
  };
  return consulta;
}

function cargar() {
  return POST(new Request(URL, { method: "POST", headers: { "Content-Type": "image/jpeg" },
    body: new Uint8Array([0xff, 0xd8, 0xff, 0x00]) }));
}

function confirmar(datos: Record<string, unknown>) {
  return POST(new Request(URL, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ texto: TEXTO, destino: "revision", ...datos }) }));
}

describe("POST /api/foto", () => {
  beforeEach(() => {
    fila = null;
    perdioTransicion = false;
    cupoHora = true;
    cupoInstancia = true;
    reservas.length = 0;
    pedirJSON.mockReset();
    pedirJSON.mockResolvedValueOnce({ ok: true, legible: true, incompleta: false, texto: TEXTO });
    pedirJSON.mockResolvedValue({ ok: true, cumple: true, comentario: "La idea principal está al inicio.", errores: [] });
  });

  it.each([undefined, "   ", "a".repeat(501)])("rechaza la consulta inválida (%s) antes de revisar", async (consulta) => {
    const lectura = await (await cargar()).json();
    expect((await confirmar({ ...lectura, corregida: false, consulta })).status).toBe(400);
    expect(pedirJSON).toHaveBeenCalledTimes(1);
    expect(fila?.estado).toBe("pendiente");
  });

  it("confirma para el quiz sin consulta ni revisión", async () => {
    const lectura = await (await cargar()).json();
    const res = await confirmar({ ...lectura, destino: "quiz" });
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
    expect(pedirJSON).toHaveBeenCalledTimes(1);
  });

  it.each([
    [TEXTO, true, "primera"],
    ["Los árboles limpian el aire de la ciudad.", false, "corregida"],
  ])("clasifica la confirmación de %s como corresponde", async (texto, corregida, estado) => {
    const lectura = await (await cargar()).json();
    const res = await confirmar({ ...lectura, texto, corregida, consulta: ` ${CONSULTA} ` });
    expect(res.status).toBe(200);
    expect(fila?.estado).toBe(estado);
    expect(pedirJSON.mock.calls[1][1]).toMatchObject({ accion: "revisar", texto, consulta: CONSULTA });
    expect((await confirmar({ ...lectura, texto, consulta: CONSULTA })).status).toBe(409);
    expect(pedirJSON).toHaveBeenCalledTimes(2);
  });

  it("devuelve conflicto si la transición concurrente no actualizó ninguna fila", async () => {
    const lectura = await (await cargar()).json();
    perdioTransicion = true;
    const res = await confirmar({ ...lectura, consulta: CONSULTA });
    expect(res.status).toBe(409);
    expect(await res.json()).toHaveProperty("error");
  });

  it("registra la lectura fallida para el panel sin entregar un comprobante", async () => {
    pedirJSON.mockReset().mockRejectedValue(new Error("motor caído"));
    const res = await cargar();
    expect(res.status).toBe(502);
    expect(await res.json()).not.toHaveProperty("token");
    expect(fila?.estado).toBe("fallo_lectura");
  });

  it("devuelve la marca de truncamiento sin emitir un comprobante", async () => {
    pedirJSON.mockReset().mockResolvedValue({ ok: true, legible: true, incompleta: true, texto: "a".repeat(5000) });
    const res = await cargar();
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ incompleta: true });
    expect(fila).toBeNull();
  });

  it("responde 429 sin llamar al motor si el alumno agotó las fotos de la hora", async () => {
    cupoHora = false;
    const res = await cargar();
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/máximo de fotos/);
    expect(pedirJSON).not.toHaveBeenCalled();
    expect(reservas).toEqual([["reservar_uso_ruta", { p_ruta: "foto" }]]);
  });

  it("si no le toca turno responde 429 sin gastar el tope por hora", async () => {
    cupoInstancia = false;
    const res = await cargar();
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/muchas consultas/);
    expect(reservas).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("responde 413 a una imagen que pasa del tope sin leerla", async () => {
    const res = await POST(new Request(URL, { method: "POST",
      headers: { "Content-Type": "image/jpeg", "content-length": "700000" }, body: new Uint8Array([0xff, 0xd8, 0xff]) }));
    expect(res.status).toBe(413);
    expect(reservas).toHaveLength(0);
  });

  it("responde 413 a una confirmación demasiado grande", async () => {
    const res = await confirmar({ relleno: "a".repeat(70_000) });
    expect(res.status).toBe(413);
  });

  it("valida el cuerpo antes de tomar el cupo compartido", async () => {
    cupoInstancia = false;
    const res = await POST(new Request(URL, { method: "POST", headers: { "Content-Type": "image/jpeg" },
      body: new Uint8Array([0x00, 0x01, 0x02]) }));
    expect(res.status).toBe(400);
  });

  it("solo un pedido reclama la revisión: el simultáneo recibe 409 y el motor revisa una vez", async () => {
    const lectura = await (await cargar()).json();
    let soltar: (valor: unknown) => void = () => {};
    pedirJSON.mockReset().mockImplementation(() => new Promise((ok) => { soltar = ok; }));
    const primera = confirmar({ ...lectura, consulta: CONSULTA });
    await vi.waitFor(() => expect(pedirJSON).toHaveBeenCalledTimes(1));
    expect(fila?.estado).toBe("revisando");
    const segunda = await confirmar({ ...lectura, consulta: CONSULTA });
    expect(segunda.status).toBe(409);
    soltar({ ok: true, cumple: true, comentario: "Bien.", errores: [] });
    expect((await primera).status).toBe(200);
    expect(fila?.estado).toBe("primera");
    expect(pedirJSON).toHaveBeenCalledTimes(1);
  });

  it("dos confirmaciones a la vez: una revisa y la otra recibe 409", async () => {
    const lectura = await (await cargar()).json();
    pedirJSON.mockReset().mockResolvedValue({ ok: true, cumple: true, comentario: "Bien.", errores: [] });
    const estados = (await Promise.all([
      confirmar({ ...lectura, consulta: CONSULTA }), confirmar({ ...lectura, consulta: CONSULTA }),
    ])).map((res) => res.status).sort();
    expect(estados).toEqual([200, 409]);
    expect(pedirJSON).toHaveBeenCalledTimes(1);
  });

  it("si la revisión falla, la transcripción vuelve a pendiente para reintentar", async () => {
    const lectura = await (await cargar()).json();
    pedirJSON.mockReset().mockRejectedValue(new Error("motor caído"));
    expect((await confirmar({ ...lectura, consulta: CONSULTA })).status).toBe(502);
    expect(fila?.estado).toBe("pendiente");
    pedirJSON.mockReset().mockResolvedValue({ ok: true, cumple: true, comentario: "Bien.", errores: [] });
    expect((await confirmar({ ...lectura, consulta: CONSULTA })).status).toBe(200);
    expect(fila?.estado).toBe("primera");
  });
});
