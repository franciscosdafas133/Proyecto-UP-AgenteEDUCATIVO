import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GALLETA_FECHA } from "@/lib/probador";

const pedirJSON = vi.fn();
const ID = "00000000-0000-4000-8000-000000000001";
const item = { id: "i1", tema: "sustantivo", formato: "texto", enunciado: "Escribe el plural.", texto: "examen" };

let esDemo = false;
let rolPerfil = "alumno";
let perfilFalla: false | "error" | "rechazo" = false;
let consultasPerfiles = 0;
let galletas: Record<string, string> = {};
let intento: Record<string, unknown>;

function estado(finaliza: number) {
  return {
    secciones: [{ titulo: "Sustantivo", puntos: 1, items: [item] }],
    tiempos: [15, 20, 30],
    vistas: [{ ...item, campos: [{ id: "0", etiqueta: "Plural", opciones: [] }] }],
    respuestas: { i1: { "0": "" } },
    posicion: 0, restante: 60_000, finaliza, resultados: null, entregado: false, pausas: 0,
  };
}

function consulta(resultado: () => unknown, lista: unknown[] = []) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: () => {
      const salida = resultado();
      return salida && typeof (salida as PromiseLike<unknown>).then === "function"
        ? salida
        : Promise.resolve(salida);
    },
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve({ data: lista, error: null }).then(ok, mal),
  };
  return nodo;
}

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (n: string) => (n in galletas ? { name: n, value: galletas[n] } : undefined) }),
}));
vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));
vi.mock("@/lib/practica", async () => ({
  cupoPractica: (await import("@/lib/pruebas/cupo")).cupoFalso(),
}));
vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => null }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: {
      getSession: async () => ({ data: { session: null }, error: null }),
      getUser: async () => ({ data: { user: { id: "u1" } }, error: null }),
    },
    rpc: async () => ({ data: true, error: null }),
    from: (tabla: string) => {
      if (tabla === "perfiles") {
        consultasPerfiles += 1;
        return consulta(() => {
          if (perfilFalla === "error") return { data: null, error: { code: "57014" } };
          if (perfilFalla === "rechazo") return Promise.reject(new Error("sin red"));
          return { data: { rol: rolPerfil, es_demo: esDemo }, error: null };
        });
      }
      return consulta(() => ({ data: { id: "curso" }, error: null }));
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      select: () => consulta(() => ({ data: intento, error: null }), []),
      update: (fila: Record<string, unknown>) => consulta(() => {
        intento = {
          ...intento,
          estado: fila.estado ?? intento.estado,
          version: typeof fila.version === "number" ? fila.version : intento.version,
        };
        return { data: { id: ID }, error: null };
      }),
      insert: () => ({
        select: () => ({ single: async () => ({ data: { id: ID, version: 1 }, error: null }) }),
      }),
    }),
  }),
}));

import { GET, POST } from "./route";

function pedirPost(cuerpo: Record<string, unknown>) {
  return POST(new Request("http://localhost/api/quiz", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(cuerpo),
  }));
}

beforeEach(() => {
  esDemo = false;
  rolPerfil = "alumno";
  perfilFalla = false;
  consultasPerfiles = 0;
  galletas = {};
  process.env.QUIZ_CLAVE_RESPUESTAS = "clave-de-prueba-quiz";
  intento = { id: ID, titulo: "Quiz", version: 1, de_prueba: false, estado: estado(Date.now() + 60_000) };
  pedirJSON.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("GET /api/quiz · fecha de prueba", () => {
  beforeEach(() => {
    // 20/1 en Lima: hoy corresponde «parcial»; con fecha 12/1 corresponde «practica-1».
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2027-01-20T15:00:00Z") });
  });

  it("en cuenta de demostración con fecha del 12/1 calcula la próxima evaluación con esa fecha", async () => {
    esDemo = true;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const res = await GET();
    expect(res.status).toBe(200);
    expect((await res.json()).proxima).toBe("practica-1");
  });

  it("en cuenta real con la cookie copiada usa la fecha de hoy", async () => {
    esDemo = false;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const res = await GET();
    expect(res.status).toBe(200);
    expect((await res.json()).proxima).toBe("parcial");
  });

  it("en cuenta real sin cookie usa hoy y no consulta perfiles", async () => {
    esDemo = false;
    const res = await GET();
    expect(res.status).toBe(200);
    expect((await res.json()).proxima).toBe("parcial");
    expect(consultasPerfiles).toBe(0);
  });

  it.each(["error", "rechazo"] as const)("si falla la lectura del perfil (%s) vale hoy", async (fallo) => {
    esDemo = true;
    perfilFalla = fallo;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const res = await GET();
    expect(res.status).toBe(200);
    expect((await res.json()).proxima).toBe("parcial");
  });
});

describe("POST /api/quiz · fecha de prueba al armar", () => {
  beforeEach(() => {
    const { secciones, tiempos, vistas } = estado(0);
    pedirJSON.mockResolvedValue({ ok: true, secciones, tiempos, vistas });
  });

  it("en cuenta de demostración con fecha envía cuenta_prueba y fecha_prueba de la cookie, ignorando el cuerpo", async () => {
    esDemo = true;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const res = await pedirPost({
      accion: "armar", modo: "temas", temas: ["sustantivo"],
      cuenta_prueba: false, fecha_prueba: "2027-02-18",
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(true);
    expect(enviado.fecha_prueba).toBe("2027-01-12");
  });

  it("en cuenta real con la cookie copiada y campos en el cuerpo envía cuenta_prueba en false y sin fecha_prueba", async () => {
    esDemo = false;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const res = await pedirPost({
      accion: "armar", modo: "temas", temas: ["sustantivo"],
      cuenta_prueba: true, fecha_prueba: "2027-01-12",
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(false);
    expect(enviado).not.toHaveProperty("fecha_prueba");
  });
});

describe("POST /api/quiz · fecha de prueba al corregir", () => {
  beforeEach(() => {
    pedirJSON.mockResolvedValue({ ok: true, resultados: [] });
  });

  it("en cuenta de demostración con fecha envía cuenta_prueba y fecha_prueba de la cookie, ignorando el cuerpo", async () => {
    esDemo = true;
    galletas[GALLETA_FECHA] = "2027-01-12";
    intento = { id: ID, titulo: "Quiz", version: 1, de_prueba: true, estado: estado(Date.now() + 60_000) };
    const res = await pedirPost({
      accion: "entregar", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version: 1,
      cuenta_prueba: false, fecha_prueba: "2027-02-18",
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(true);
    expect(enviado.fecha_prueba).toBe("2027-01-12");
  });

  it("en cuenta real con la cookie copiada y campos en el cuerpo envía cuenta_prueba en false sin consultar perfiles", async () => {
    esDemo = false;
    galletas[GALLETA_FECHA] = "2027-01-12";
    intento = { id: ID, titulo: "Quiz", version: 1, de_prueba: false, estado: estado(Date.now() + 60_000) };
    const res = await pedirPost({
      accion: "entregar", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version: 1,
      cuenta_prueba: true, fecha_prueba: "2027-01-12",
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(false);
    expect(enviado).not.toHaveProperty("fecha_prueba");
    expect(consultasPerfiles).toBe(0);
  });

  it("en docente real (de_prueba en true) con cookie copiada sigue enviando cuenta_prueba en false", async () => {
    esDemo = false;
    rolPerfil = "docente";
    galletas[GALLETA_FECHA] = "2027-01-12";
    intento = { id: ID, titulo: "Quiz", version: 1, de_prueba: true, estado: estado(Date.now() + 60_000) };
    const res = await pedirPost({
      accion: "entregar", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version: 1,
      cuenta_prueba: true, fecha_prueba: "2027-01-12",
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(false);
    expect(enviado).not.toHaveProperty("fecha_prueba");
  });

  it("si falla la lectura del perfil al corregir vale hoy (cuenta_prueba en false)", async () => {
    esDemo = true;
    perfilFalla = "error";
    galletas[GALLETA_FECHA] = "2027-01-12";
    intento = { id: ID, titulo: "Quiz", version: 1, de_prueba: true, estado: estado(Date.now() + 60_000) };
    const res = await pedirPost({
      accion: "entregar", id: ID, respuestas: { i1: { "0": "exámenes" } }, posicion: 0, version: 1,
    });
    expect(res.status).toBe(200);
    const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
    expect(enviado.cuenta_prueba).toBe(false);
    expect(enviado).not.toHaveProperty("fecha_prueba");
  });
});
