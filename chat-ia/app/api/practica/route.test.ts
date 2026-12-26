import { beforeEach, describe, expect, it, vi } from "vitest";
import { cupoPractica, olvidarPausasBanco } from "@/lib/practica";

const pedirJSON = vi.fn();
let cupoHora = true;
const reservas: unknown[] = [];

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));
vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => null }));

function consulta(resultado: unknown) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: async () => resultado,
    single: async () => resultado,
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve({ data: null, count: 0, error: null }).then(ok, mal),
  };
  return nodo;
}

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) },
    from: () => consulta({ data: { id: "curso" }, error: null }),
    rpc: async (nombre: string, args: unknown) => {
      reservas.push([nombre, args]);
      return { data: cupoHora, error: null };
    },
  }),
}));
// Sin banco guardado: iniciar lo tendría que generar.
let guardado: unknown = null;
const eventos: unknown[] = [];
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      ...consulta({ data: guardado, error: null }),
      update: () => ({ eq: () => ({ eq: () => ({ eq: () => ({ select: async () => ({ data: [{ id: "p" }], error: null }) }) }) }) }),
      insert: async (fila: unknown) => { eventos.push(fila); return { error: null }; },
    }),
  }),
}));

const URL = "http://localhost/api/practica";

function pedir(cuerpo: unknown, cabeceras: Record<string, string> = {}) {
  return new Request(URL, {
    method: "POST", headers: { "Content-Type": "application/json", ...cabeceras }, body: JSON.stringify(cuerpo),
  });
}

describe("POST /api/practica", () => {
  beforeEach(() => {
    cupoHora = true;
    reservas.length = 0;
    pedirJSON.mockReset();
    olvidarPausasBanco();
    guardado = null;
    eventos.length = 0;
  });

  it("no manda al navegador las claves ni el tipo de cada parte, y registra la respuesta no evaluable", async () => {
    const parte = { texto: "CLAVE-1", tipo: "porque", claves: ["CLAVE-2"], pregunta: "CLAVE-3" };
    const banco = { casos: [{ principal: { partes: [parte], idea: "CLAVE-4" } }] };
    guardado = { id: "p", version: 2, banco_id: "b", estado: {}, contenido: banco };
    pedirJSON.mockResolvedValue({
      ok: true, banco, estado: { logradas: [true], secreto: "CLAVE-5" },
      vista: {
        fase: "principal", tema: "Coma", caso: 1, total: 3, pregunta: "¿Cómo se escribe?", partes: [parte], veredicto: "incompleta",
        mensajes: [{ tipo: "aviso", texto: "No pude revisar tu respuesta.", partes: [parte] }], ideas: [], acciones: ["responder"],
      },
      evento: { fase: "principal", caso: 0, accion: "responder", rama: "no_evaluable", nivel: 0, resultado: null, revelo: false, clasificador: null },
    });
    const uuid = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f01";
    const { POST } = await import("./route");
    const res = await POST(pedir({ accion: "responder", temaId: "coma", practicaId: uuid, version: 2, operacion: uuid, texto: "mi respuesta" }));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({
      practicaId: "p", version: 3,
      vista: {
        fase: "principal", tema: "Coma", caso: 1, total: 3, pregunta: "¿Cómo se escribe?",
        mensajes: [{ tipo: "aviso", texto: "No pude revisar tu respuesta." }], ideas: [], acciones: ["responder"],
      },
    });
    expect(eventos).toEqual([expect.objectContaining({ rama: "no_evaluable", resultado: null, clasificador: null })]);
  });

  it("responde 413 a un cuerpo demasiado grande", async () => {
    const { POST } = await import("./route");
    const res = await POST(pedir({ accion: "responder", temaId: "coma", texto: "a".repeat(70_000) }));
    expect(res.status).toBe(413);
    expect(reservas).toHaveLength(0);
  });

  it("responde 429 sin llamar al motor si el alumno agotó la práctica de la hora", async () => {
    cupoHora = false;
    const { POST } = await import("./route");
    const res = await POST(pedir({ accion: "iniciar", temaId: "coma" }));
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/máximo de pasos de práctica/);
    expect(reservas).toEqual([["reservar_uso_ruta", { p_ruta: "practica" }]]);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("mientras espera en la cola no gasta el tope por hora; lo descuenta al entrar", async () => {
    pedirJSON.mockResolvedValue({ ok: false, error: "sin_material" });
    vi.stubEnv("PLUMA_CUPO_PRACTICA", "1");
    const ocupa = cupoPractica.pedir()!;
    const { POST } = await import("./route");
    const respuesta = POST(pedir({ accion: "iniciar", temaId: "coma" }));
    await vi.waitFor(() => expect(cupoPractica.enCola()).toBe(1));
    expect(reservas).toHaveLength(0);
    ocupa.soltar();
    expect((await respuesta).status).toBe(422);
    expect(reservas).toHaveLength(1);
    expect(cupoPractica.enCurso()).toBe(0);
    vi.unstubAllEnvs();
  });

  it("tras fallar la generación del banco no la reintenta durante la pausa", async () => {
    pedirJSON.mockResolvedValue({ ok: false, error: "sin_material" });
    const { POST } = await import("./route");
    expect((await POST(pedir({ accion: "iniciar", temaId: "coma" }))).status).toBe(422);
    const segunda = await POST(pedir({ accion: "iniciar", temaId: "coma" }));
    expect(segunda.status).toBe(503);
    expect(pedirJSON).toHaveBeenCalledTimes(1);
  });
});
