import { beforeEach, describe, expect, it, vi } from "vitest";

const pedirJSON = vi.fn();
let intento: Record<string, unknown>;
const guardados: Record<string, unknown>[] = [];

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));

vi.mock("@/lib/practica", () => ({
  tomarCupoPractica: () => true,
  soltarCupoPractica: () => undefined,
}));

vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => null }));

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({ auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) } }),
}));

function consulta(resultado: () => unknown) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    maybeSingle: async () => resultado(),
  };
  return nodo;
}

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      select: () => consulta(() => ({ data: intento, error: null })),
      update: (fila: Record<string, unknown>) => {
        guardados.push(fila);
        return consulta(() => ({ data: { id: "q" }, error: null }));
      },
    }),
  }),
}));

const ID = "00000000-0000-4000-8000-000000000001";
const item = { id: "i1", tema: "sustantivo", formato: "texto", enunciado: "Escribe el plural.", texto: "examen" };

function estado(finaliza: number) {
  return {
    secciones: [{ titulo: "Sustantivo", puntos: 1, items: [item] }],
    tiempos: [15, 20, 30],
    vistas: [{ ...item, campos: [{ id: "0", etiqueta: "Plural", opciones: [] }] }],
    respuestas: { i1: { "0": "" } },
    posicion: 0, restante: 60_000, finaliza, resultados: null, entregado: false,
  };
}

function entregar(respuesta: string) {
  return new Request("http://localhost/api/quiz", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ accion: "entregar", id: ID, respuestas: { i1: { "0": respuesta } }, posicion: 0, version: 1 }),
  });
}

describe("POST /api/quiz al vencer el tiempo", () => {
  beforeEach(() => {
    guardados.length = 0;
    pedirJSON.mockReset();
    pedirJSON.mockResolvedValue({ ok: true, resultados: [] });
  });

  it("guarda las respuestas que llegan con la entrega automática", async () => {
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() - 2_000) };
    const { POST } = await import("./route");
    const res = await POST(entregar("exámenes"));
    expect(res.status).toBe(200);
    expect(pedirJSON.mock.calls[0][1]).toMatchObject({ accion: "corregir", respuestas: { i1: { "0": "exámenes" } } });
    expect((await res.json()).respuestas).toEqual({ i1: { "0": "exámenes" } });
  });

  it("no acepta respuestas enviadas mucho después del final", async () => {
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() - 5 * 60_000) };
    const { POST } = await import("./route");
    const res = await POST(entregar("exámenes"));
    expect(res.status).toBe(200);
    expect(pedirJSON.mock.calls[0][1]).toMatchObject({ respuestas: { i1: { "0": "" } } });
  });
});
