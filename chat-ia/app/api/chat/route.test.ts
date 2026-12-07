import { beforeEach, describe, expect, it, vi } from "vitest";

const tomarCupo = vi.fn(() => true);
const soltarCupo = vi.fn();
const ejecutarPython = vi.fn();
const createClient = vi.fn();

vi.mock("@/lib/pluma-proceso", () => ({
  tomarCupo: () => tomarCupo(),
  soltarCupo: () => soltarCupo(),
  ejecutarPython: (...args: unknown[]) => ejecutarPython(...args),
  mensajeAlumno: () => "Pluma no pudo responder. Inténtalo otra vez.",
}));

vi.mock("@/lib/supabase/server", () => ({
  createClient: () => createClient(),
}));

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => null,
}));

function cadena(alLeer: unknown, alEsperar: unknown = { data: [], error: null }) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: async () => alLeer,
    insert: () => {
      const resultado = Promise.resolve({ data: { id: "turno-1" }, error: null });
      return Object.assign(resultado, {
        select: () => ({
          maybeSingle: async () => ({ data: { id: "turno-1" }, error: null }),
        }),
      });
    },
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve(alEsperar).then(ok, mal),
  };
  return nodo;
}

function cliente(opciones: {
  user?: { id: string } | null;
  perfil?: Record<string, unknown> | null;
  reservado?: boolean;
  turnos?: unknown[];
  errorTurnos?: { code: string } | null;
}) {
  return {
    auth: { getUser: async () => ({ data: { user: opciones.user ?? null } }) },
    from: (tabla: string) => {
      if (tabla === "perfiles") return cadena({ data: opciones.perfil ?? null, error: null });
      if (tabla === "cursos") return cadena({ data: { id: "curso" }, error: null });
      if (tabla === "sesiones") return cadena({ data: { id: "sesion" }, error: null });
      if (tabla === "turnos") return cadena(null, { data: opciones.turnos ?? [], error: opciones.errorTurnos ?? null });
      return cadena({ data: null, error: null });
    },
    rpc: async (nombre: string) => {
      if (nombre === "reservar_uso") return { data: opciones.reservado ?? true, error: null };
      return { data: null, error: null };
    },
  };
}

const aviso = {
  consentimiento_en: "2026-12-02T00:00:00Z",
  consentimiento_version: "2026-12-02d",
  rol: "alumno",
  es_demo: false,
};

describe("POST /api/chat", () => {
  beforeEach(() => {
    tomarCupo.mockReset();
    tomarCupo.mockReturnValue(true);
    soltarCupo.mockReset();
    ejecutarPython.mockReset();
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "respuesta" }), stderr: "no copiar" });
    createClient.mockReset();
  });

  it("rechaza content null antes de consultar Supabase", async () => {
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: null }] }),
    }));
    expect(res.status).toBe(400);
    expect(createClient).not.toHaveBeenCalled();
  });

  it("abre el chat aunque el aviso esté desactualizado", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: { ...aviso, consentimiento_version: "anterior" },
    }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(200);
    expect(ejecutarPython).toHaveBeenCalled();
  });

  it("responde 429 si la reserva del cupo no entra", async () => {
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso, reservado: false }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(429);
    expect(await res.text()).toMatch(/máximo/);
    expect(ejecutarPython).not.toHaveBeenCalled();
    expect(soltarCupo).toHaveBeenCalled();
  });

  it("responde 429 si la instancia ya tiene dos procesos", async () => {
    tomarCupo.mockReturnValue(false);
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(429);
    expect(await res.text()).toMatch(/ocupada/);
    expect(ejecutarPython).not.toHaveBeenCalled();
  });

  it("un reintento sin turnos guardados manda la pregunta nueva", async () => {
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso, turnos: [] }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "Pregunta nueva" }], regenerar: false }),
    }));
    expect(res.status).toBe(200);
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.messages.at(-1)).toEqual({ role: "user", content: "Pregunta nueva" });
  });

  it("al abortar la petición no deja la respuesta a medias", async () => {
    ejecutarPython.mockImplementation((_script: unknown, _entrada: unknown, signal: AbortSignal) =>
      new Promise((resolve) => {
        if (signal.aborted) {
          resolve({ code: null, stdout: "", stderr: "" });
          return;
        }
        signal.addEventListener("abort", () => resolve({ code: null, stdout: "", stderr: "" }));
      }));
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso, turnos: [] }));
    const { POST } = await import("./route");
    const control = new AbortController();
    const pendiente = POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      signal: control.signal,
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    control.abort();
    const res = await pendiente;
    expect(res.status).toBe(499);
    expect(soltarCupo).toHaveBeenCalled();
  });

  it("regenerar sin una pregunta guardada no responde otra", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: aviso,
      turnos: [{ rol: "user", texto_anonimizado: "Pregunta A" }],
    }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "Pregunta B" }], regenerar: true }),
    }));
    expect(res.status).toBe(400);
    expect(ejecutarPython).not.toHaveBeenCalled();
  });

  it("si no puede leer el historial no responde con contexto vacío", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: aviso,
      errorTurnos: { code: "57014" },
    }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(500);
    expect(ejecutarPython).not.toHaveBeenCalled();
    expect(soltarCupo).toHaveBeenCalled();
  });

  it("el mismo id de solicitud no inserta dos preguntas", async () => {
    const solicitud = "11111111-1111-4111-8111-111111111111";
    const sesion = "22222222-2222-4222-8222-222222222222";
    const pregunta = "¿Qué es la tilde diacrítica?";
    const turnos: { id: string; rol: string; texto_anonimizado: string }[] = [];
    let preguntas = 0;
    createClient.mockResolvedValue({
      auth: { getUser: async () => ({ data: { user: { id: "u1" } } }) },
      from: (tabla: string) => {
        if (tabla === "perfiles") return cadena({ data: aviso, error: null });
        if (tabla === "cursos") return cadena({ data: { id: "curso" }, error: null });
        if (tabla === "sesiones") return cadena({ data: { id: sesion }, error: null });
        if (tabla === "turnos") {
          return {
            select: () => ({
              eq: () => ({
                order: () => ({
                  order: () => ({
                    limit: async () => ({ data: [...turnos], error: null }),
                  }),
                }),
              }),
            }),
            insert: async (fila: { id?: string; rol: string; texto_anonimizado?: string }) => {
              if (fila.rol === "user") {
                preguntas += 1;
                turnos.unshift({ id: fila.id ?? "turno-1", rol: "user", texto_anonimizado: fila.texto_anonimizado ?? "" });
              }
              return { error: null };
            },
          };
        }
        return cadena({ data: null, error: null });
      },
      rpc: async (nombre: string) => {
        if (nombre === "reservar_uso") return { data: true, error: null };
        return { data: null, error: null };
      },
    });
    const { POST } = await import("./route");
    const cuerpo = JSON.stringify({
      messages: [{ role: "user", content: pregunta }],
      sesionId: sesion,
      solicitudId: solicitud,
    });
    const primera = await POST(new Request("https://pluma.local/api/chat", { method: "POST", body: cuerpo }));
    const segunda = await POST(new Request("https://pluma.local/api/chat", { method: "POST", body: cuerpo }));
    expect(primera.status).toBe(200);
    expect(segunda.status).toBe(200);
    expect(preguntas).toBe(1);
    expect(turnos.filter((turno) => turno.rol === "user")).toHaveLength(1);
  });
});
