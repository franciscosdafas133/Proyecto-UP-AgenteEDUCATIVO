import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const pedirJSON = vi.fn();
let intento: Record<string, unknown>;
const guardados: Record<string, unknown>[] = [];
let cupoHora = true;
let cupoInstancia = true;
const reservas: string[] = [];

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));

vi.mock("@/lib/practica", async () => ({
  cupoPractica: (await import("@/lib/pruebas/cupo")).cupoFalso(() => cupoInstancia),
}));

vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => null }));

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) },
    rpc: async (nombre: string) => {
      reservas.push(nombre);
      return { data: cupoHora, error: null };
    },
    from: () => consulta(() => ({ data: { id: "curso" }, error: null })),
  }),
}));

function consulta(resultado: () => unknown) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: async () => resultado(),
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve({ data: [intento], error: null }).then(ok, mal),
  };
  return nodo;
}

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      select: () => consulta(() => ({ data: intento, error: null })),
      update: (fila: Record<string, unknown>) => {
        guardados.push(fila);
        intento = {
          ...intento,
          estado: fila.estado ?? intento.estado,
          version: typeof fila.version === "number" ? fila.version : intento.version,
        };
        return consulta(() => ({ data: { id: ID }, error: null }));
      },
      insert: (fila: Record<string, unknown>) => {
        guardados.push(fila);
        return { select: () => ({ single: async () => ({ data: { id: ID, version: 1 }, error: null }) }) };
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
    cupoHora = true;
    cupoInstancia = true;
    reservas.length = 0;
    process.env.QUIZ_CLAVE_RESPUESTAS = "clave-de-prueba-quiz";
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

  it("guarda el borrador y, al vencer, cierra con ese texto", async () => {
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    const { POST } = await import("./route");
    const borrador = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "borrador", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version: 1 }),
    }));
    expect(borrador.status).toBe(200);
    expect((await borrador.json()).respuestas).toEqual({ i1: { "0": "exámenes" } });
    const guardado = intento.estado as { finaliza: number; respuestas: Record<string, Record<string, string>> };
    expect(guardado.respuestas.i1["0"]).toBe("exámenes");
    guardado.finaliza = Date.now() - 5 * 60_000;
    pedirJSON.mockClear();
    const abierto = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "abrir", id: ID }),
    }));
    expect(abierto.status).toBe(200);
    expect(pedirJSON.mock.calls[0][1]).toMatchObject({ respuestas: { i1: { "0": "exámenes" } } });
    expect((await abierto.json()).entregado).toBe(true);
  });

  it("reintenta la corrección con el texto canónico, no el anonimizado", async () => {
    const texto = "soy Ana y mi correo es ana@up.edu.pe";
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    pedirJSON.mockResolvedValueOnce({ ok: false });
    const { POST } = await import("./route");
    const primera = await POST(entregar(texto));
    expect(primera.status).toBe(200);
    const vista = await primera.json();
    expect(vista.respuestas).toEqual({ i1: { "0": texto } });
    const guardado = intento.estado as { respuestas: { i1: { "0": string } }; textoCifrado?: string };
    expect(guardado.respuestas.i1["0"]).not.toContain("ana@up.edu.pe");
    expect(guardado.respuestas.i1["0"]).toContain("[correo]");
    expect(guardado.textoCifrado).toBeTruthy();
    pedirJSON.mockResolvedValueOnce({ ok: true, resultados: [] });
    const segunda = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        accion: "entregar", id: ID, respuestas: { i1: { "0": "otro texto" } }, posicion: 0, version: vista.version,
      }),
    }));
    expect(segunda.status).toBe(200);
    const enviado = pedirJSON.mock.calls.at(-1)?.[1] as { respuestas: { i1: { "0": string } } };
    expect(enviado.respuestas).toEqual({ i1: { "0": texto } });
  });

  it("una segunda entrega no cambia las respuestas ni la nota (D3)", async () => {
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    pedirJSON.mockResolvedValueOnce({
      ok: true,
      resultados: [{ id: "i1", tema: "sustantivo", formato: "texto", puntos: 0, maximo: 1, tipoError: "plural",
        fraccion: 0, mal: ["0"], faltas: [], explicacion: "El plural de examen es exámenes." }],
    });
    const { POST } = await import("./route");
    const primera = await POST(entregar("examenes"));
    expect(primera.status).toBe(200);
    const vista = await primera.json();
    expect(vista.entregado).toBe(true);
    const notaGuardada = JSON.stringify((intento.estado as { resultados: unknown }).resultados);
    const guardadosAntes = guardados.length;
    pedirJSON.mockClear();

    for (const version of [vista.version, 1]) {
      const otra = await POST(new Request("http://localhost/api/quiz", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ accion: "entregar", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version }),
      }));
      expect(otra.status).toBe(200);
      expect((await otra.json()).respuestas).toEqual({ i1: { "0": "examenes" } });
    }
    expect(pedirJSON).not.toHaveBeenCalled();
    expect(guardados.length).toBe(guardadosAntes);
    expect(JSON.stringify((intento.estado as { resultados: unknown }).resultados)).toBe(notaGuardada);
  });

  it("al listar cierra el intento vencido con el borrador guardado", async () => {
    const base = estado(Date.now() - 60_000);
    base.respuestas = { i1: { "0": "exámenes" } };
    intento = { id: ID, titulo: "Quiz", version: 1, estado: base };
    const { GET } = await import("./route");
    const res = await GET();
    expect(res.status).toBe(200);
    const guardado = intento.estado as { entregado: boolean; finaliza: number | null; respuestas: { i1: { "0": string } } };
    expect(guardado.entregado).toBe(true);
    expect(guardado.finaliza).toBeNull();
    expect(guardado.respuestas).toEqual({ i1: { "0": "exámenes" } });
  });

  it("sin cupo de la hora entrega el quiz y deja la corrección pendiente", async () => {
    cupoHora = false;
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    const { POST } = await import("./route");
    const res = await POST(entregar("exámenes"));
    expect(res.status).toBe(200);
    expect((await res.json()).entregado).toBe(true);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("si no le toca turno entrega el quiz, deja la corrección pendiente y no gasta el tope por hora", async () => {
    cupoInstancia = false;
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    const { POST } = await import("./route");
    const res = await POST(entregar("exámenes"));
    expect(res.status).toBe(200);
    expect(await res.json()).toMatchObject({ entregado: true, resultados: null });
    expect(reservas).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("responde 413 a un cuerpo demasiado grande", async () => {
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json", "content-length": String(600 * 1024) }, body: "{}",
    }));
    expect(res.status).toBe(413);
  });

  it("limita las pausas del quiz con reloj", async () => {
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    const { POST } = await import("./route");
    const pedir = (cuerpo: Record<string, unknown>) => POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: ID, ...cuerpo }),
    }));
    for (let i = 0; i < 3; i += 1) {
      const version = intento.version as number;
      expect((await pedir({ accion: "pausar", respuestas: {}, posicion: 0, version })).status).toBe(200);
      expect((await pedir({ accion: "reanudar" })).status).toBe(200);
    }
    const cuarta = await pedir({ accion: "pausar", respuestas: {}, posicion: 0, version: intento.version });
    expect(cuarta.status).toBe(409);
    expect((await cuarta.json()).error).toMatch(/3 pausas/);
  });
});

describe("GET /api/quiz", () => {
  afterEach(() => vi.useRealTimers());

  it.each([
    ["2027-01-14T04:59:00Z", "practica-1"], // en Lima todavía es 13 de enero
    ["2027-01-14T05:00:00Z", "parcial"],
    ["2027-02-18T05:00:00Z", null],
  ])("a las %s la próxima evaluación es %s", async (ahora, proxima) => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date(ahora) });
    intento = { id: ID, titulo: "Quiz", version: 1, estado: null };
    const { GET } = await import("./route");
    expect((await (await GET()).json()).proxima).toBe(proxima);
  });
});

describe("POST /api/quiz al armar", () => {
  it.each([
    [{ modo: "practica-1", temas: [] }, "practica-1", "Simulacro de la Práctica 1"],
    [{ modo: "temas", temas: [], pedido: "PC1" }, "practica-1", "Simulacro de la Práctica 1"],
    [{ modo: "final", temas: [] }, "final", "Simulacro del final"],
    [{ modo: "temas", temas: ["sustantivo"], pedido: "PC1" }, "temas", "Quiz de Sustantivo"],
  ])("con %j pide %s y lo titula «%s»", async (cuerpo, modo, titulo) => {
    cupoHora = cupoInstancia = true;
    intento = { id: ID, titulo: "Quiz", version: 1, estado: null };
    const { secciones, tiempos, vistas } = estado(0);
    pedirJSON.mockReset().mockResolvedValue({ ok: true, secciones, tiempos, vistas });
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ accion: "armar", ...cuerpo }),
    }));
    expect(res.status).toBe(200);
    expect(pedirJSON.mock.calls[0][1]).toMatchObject({ modo });
    expect((await res.json()).titulo).toBe(titulo);
  });

  it("rechaza un simulacro que no existe sin llamar al motor", async () => {
    pedirJSON.mockReset();
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "armar", modo: "practica-4", temas: [] }),
    }));
    expect(res.status).toBe(400);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("si no le toca turno responde 429 sin gastar el tope por hora", async () => {
    cupoInstancia = false;
    reservas.length = 0;
    pedirJSON.mockReset();
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "armar", modo: "temas", temas: ["sustantivo"] }),
    }));
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/muchas consultas/);
    expect(reservas).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
    cupoInstancia = true;
  });

  it("responde 429 sin llamar al motor si el alumno agotó los quizzes de la hora", async () => {
    cupoHora = false;
    pedirJSON.mockReset();
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "armar", modo: "temas", temas: ["sustantivo"] }),
    }));
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/máximo de quizzes/);
    expect(pedirJSON).not.toHaveBeenCalled();
  });
});
