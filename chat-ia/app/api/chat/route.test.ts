import { beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";

const tomarCupo = vi.fn(() => true);
const soltarCupo = vi.fn();
const ejecutarPython = vi.fn();
const createClient = vi.fn();
const crearServicio = vi.fn();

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
  crearServicio: () => crearServicio(),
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
  prueba?: unknown;
}) {
  return {
    auth: { getUser: async () => ({ data: { user: opciones.user ?? null } }) },
    from: (tabla: string) => {
      if (tabla === "perfiles") return cadena({ data: opciones.perfil ?? null, error: null });
      if (tabla === "cursos") return cadena({ data: { id: "curso" }, error: null });
      if (tabla === "sesiones") return cadena({ data: { id: "sesion" }, error: null });
      if (tabla === "turnos") return cadena(null, { data: opciones.turnos ?? [], error: null });
      return cadena({ data: null, error: null });
    },
    rpc: vi.fn(async (nombre: string) => {
      if (nombre === "reservar_uso") return { data: opciones.reservado ?? true, error: null };
      return { data: opciones.prueba ?? null, error: null };
    }),
  };
}

const aviso = {
  consentimiento_en: "2026-12-02T00:00:00Z",
  consentimiento_version: VERSION_AVISO,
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
    crearServicio.mockReset();
    crearServicio.mockReturnValue(null);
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

  it("rechaza un aviso de otra versión antes de Python", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: { ...aviso, consentimiento_version: "anterior" },
    }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(403);
    expect(await res.json()).toEqual({ error: "aviso" });
    expect(ejecutarPython).not.toHaveBeenCalled();
    expect(tomarCupo).not.toHaveBeenCalled();
  });

  it("rechaza a quien nunca aceptó el aviso antes de Python", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: { ...aviso, consentimiento_en: null, consentimiento_version: null },
    }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(403);
    expect(ejecutarPython).not.toHaveBeenCalled();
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

  it("lee con el usuario y solo guarda por el servidor el estado anonimizado y versionado", async () => {
    const alumno = cliente({ user: { id: "u1" }, perfil: aviso, prueba: { estado: {}, version: 2 } });
    const servicio = cliente({});
    createClient.mockResolvedValue(alumno);
    crearServicio.mockReturnValue(servicio);
    ejecutarPython.mockResolvedValue({
      code: 0,
      stdout: JSON.stringify({ texto: "respuesta", prueba: { revision: { texto: "correo@example.com" } } }),
    });
    const sesion = "00000000-0000-4000-8000-000000000024";
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: sesion, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(await res.text()).toBe("respuesta");
    expect(alumno.rpc.mock.calls.map(([nombre]) => nombre)).toEqual(["reservar_uso", "leer_prueba"]);
    expect(servicio.rpc).toHaveBeenCalledExactlyOnceWith("guardar_prueba_servidor", {
      p_sesion: sesion, p_usuario: "u1", p_estado: { revision: { texto: "[correo]" } }, p_version: 2,
    });
  });

  it.each([
    { prueba: { revision: {} }, hayServicio: false },
    { prueba: ["estado inválido"], hayServicio: true },
  ])("omite la escritura si no hay servicio o el estado es inválido ($hayServicio)", async ({ prueba, hayServicio }) => {
    const alumno = cliente({ user: { id: "u1" }, perfil: aviso });
    const servicio = cliente({});
    createClient.mockResolvedValue(alumno);
    if (hayServicio) crearServicio.mockReturnValue(servicio);
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "respuesta", prueba }) });
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(await res.text()).toContain("No pude guardar el avance de la prueba.");
    expect(alumno.rpc.mock.calls.map(([nombre]) => nombre)).toEqual(["reservar_uso", "leer_prueba"]);
    expect(servicio.rpc).not.toHaveBeenCalled();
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
});
