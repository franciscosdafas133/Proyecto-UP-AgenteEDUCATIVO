import { beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";
import { NDJSON_CHAT } from "@/lib/flujo-chat";

const tomarCupo = vi.fn<(usuario?: string) => boolean>(() => true);
const soltarCupo = vi.fn<(usuario?: string) => void>();
const ejecutarPython = vi.fn();
const createClient = vi.fn();
const crearServicio = vi.fn();
const usarServidor = vi.fn(() => false);
const abrirFlujo = vi.fn();

vi.mock("@/lib/pluma-proceso", async () => ({
  cupoChat: (await import("@/lib/pruebas/cupo")).cupoFalso((usuario) => tomarCupo(usuario), (usuario) => soltarCupo(usuario)),
  ejecutarPython: (...args: unknown[]) => ejecutarPython(...args),
  mensajeAlumno: () => "EDÜKA no pudo responder. Inténtalo otra vez.",
}));

vi.mock("@/lib/supabase/server", () => ({
  createClient: () => createClient(),
}));

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => crearServicio(),
}));

vi.mock("@/lib/pluma-servicio", () => ({
  usarServidor: () => usarServidor(),
  abrirFlujo: (...args: unknown[]) => abrirFlujo(...args),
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
    update: () => ({
      eq: async () => ({ error: null }),
    }),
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
  errorTurnos?: { code: string } | null;
  errorRpc?: Record<string, { code: string }>;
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
    rpc: vi.fn(async (nombre: string) => {
      if (nombre === "reservar_uso") return { data: opciones.reservado ?? true, error: null };
      if (opciones.errorRpc?.[nombre]) return { data: null, error: opciones.errorRpc[nombre] };
      return { data: opciones.prueba ?? null, error: null };
    }),
  };
}

function flujoDe(fin: Record<string, unknown>, mostrado = "") {
  const encoder = new TextEncoder();
  return {
    cuerpo: new ReadableStream<Uint8Array>({
      start(controller) {
        if (mostrado) controller.enqueue(encoder.encode(mostrado));
        controller.close();
      },
    }),
    fin: Promise.resolve(fin),
  };
}

function memoriaTurnos() {
  const turnos: { id?: string; rol: string; texto_anonimizado?: string; pregunta_id?: string; valoracion?: number | null }[] = [];
  const supabase = {
    auth: { getUser: async () => ({ data: { user: { id: "u1" } } }) },
    from: (tabla: string) => {
      if (tabla === "perfiles") return cadena({ data: aviso, error: null });
      if (tabla === "cursos") return cadena({ data: { id: "curso" }, error: null });
      if (tabla === "sesiones") return cadena({ data: { id: "sesion" }, error: null });
      if (tabla === "turnos") {
        return {
          select: () => ({
            eq: () => ({
              order: () => ({
                order: () => ({
                  limit: async () => ({ data: turnos.map((fila) => ({ ...fila })), error: null }),
                }),
              }),
            }),
          }),
          insert: async (fila: { id?: string; rol: string; texto_anonimizado?: string; pregunta_id?: string; valoracion?: number | null }) => {
            turnos.unshift({ ...fila });
            return { error: null };
          },
          update: (cambios: { valoracion?: number | null }) => ({
            eq: async (_col: string, id: string) => {
              const fila = turnos.find((t) => t.id === id);
              if (fila && "valoracion" in cambios) fila.valoracion = cambios.valoracion;
              return { error: null };
            },
          }),
        };
      }
      return cadena({ data: null, error: null });
    },
    rpc: async (nombre: string) => {
      if (nombre === "reservar_uso") return { data: true, error: null };
      return { data: null, error: null };
    },
  };
  return { supabase, turnos };
}

async function postChat(cuerpo: unknown) {
  const { POST } = await import("./route");
  return POST(new Request("https://pluma.local/api/chat", {
    method: "POST",
    headers: { Accept: NDJSON_CHAT },
    body: JSON.stringify(cuerpo),
  }));
}

async function finDe(res: Response) {
  const crudo = (await res.text()).trim();
  const lineas = crudo
    ? crudo.split("\n").map((linea) => JSON.parse(linea) as { tipo?: string; estado?: string; persistencia?: string })
    : [];
  return { crudo, fin: lineas.at(-1) };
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
    usarServidor.mockReset();
    usarServidor.mockReturnValue(false);
    abrirFlujo.mockReset();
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

  it("responde 429 si venció la espera en la cola", async () => {
    tomarCupo.mockReturnValue(false);
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso }));
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(429);
    expect(await res.text()).toMatch(/muchas consultas/);
    expect(ejecutarPython).not.toHaveBeenCalled();
  });

  it("toma y suelta el cupo a nombre del alumno", async () => {
    createClient.mockResolvedValue(cliente({ user: { id: "u1" }, perfil: aviso }));
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "respuesta" }) });
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ messages: [{ role: "user", content: "hola" }] }),
    }));
    await res.text();
    expect(tomarCupo).toHaveBeenCalledWith("u1");
    expect(soltarCupo).toHaveBeenCalledWith("u1");
  });

  it("responde 413 si el cuerpo pasa del tope", async () => {
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST", headers: { "content-length": "6000000" }, body: "{}",
    }));
    expect(res.status).toBe(413);
    expect(tomarCupo).not.toHaveBeenCalled();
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

  it("un corte con texto queda guardado incompleto y el reintento no duplica la pregunta", async () => {
    const pregunta = "¿Qué es la tilde diacrítica?";
    const texto = "La tilde diacrítica distingue palabras.\n\n(Se me cortó la respuesta. Escribe «sigue» y la completo.)";
    const completa = "Respuesta completa.";
    const sesion = "33333333-3333-4333-8333-333333333333";
    const solicitud = "44444444-4444-4444-8444-444444444444";
    const sigueId = "55555555-5555-4555-8555-555555555555";
    const { supabase, turnos } = memoriaTurnos();
    usarServidor.mockReturnValue(true);
    abrirFlujo
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "cortado", texto }, texto))
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "ok", texto: completa }, completa))
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "ok", texto: "Sigo el tramo." }, "Sigo el tramo."));
    createClient.mockResolvedValue(supabase);
    const cuerpo = {
      messages: [{ role: "user", content: pregunta }],
      sesionId: sesion,
      solicitudId: solicitud,
    };

    const primera = await finDe(await postChat(cuerpo));
    expect(primera.fin).toEqual({ tipo: "fin", estado: "cortado" });
    expect(turnos.filter((turno) => turno.rol === "assistant").map((turno) => turno.texto_anonimizado)).toEqual([texto]);
    expect(turnos.find((turno) => turno.rol === "assistant")?.pregunta_id).toBe(solicitud);

    const reintento = await finDe(await postChat(cuerpo));
    expect(reintento.fin).toEqual({ tipo: "fin", estado: "ok", persistencia: "guardada" });
    expect(turnos.filter((turno) => turno.rol === "user")).toHaveLength(1);
    expect(turnos.find((turno) => turno.rol === "user")).toMatchObject({
      id: solicitud,
      texto_anonimizado: pregunta,
    });

    await postChat({
      messages: [{ role: "user", content: "sigue" }],
      sesionId: sesion,
      solicitudId: sigueId,
    });
    const enviado = JSON.parse(String(abrirFlujo.mock.calls[2][0])) as { messages: { role: string; content: string }[] };
    expect(enviado.messages).toEqual([
      { role: "user", content: pregunta },
      { role: "assistant", content: texto },
      { role: "assistant", content: completa },
      { role: "user", content: "sigue" },
    ]);
  });

  it("un corte sin texto y un error no guardan la respuesta", async () => {
    const { supabase, turnos } = memoriaTurnos();
    usarServidor.mockReturnValue(true);
    abrirFlujo
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "cortado" }))
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "cortado", texto: "   " }))
      .mockResolvedValueOnce(flujoDe({ tipo: "fin", estado: "error", texto: "no guardar" }));
    createClient.mockResolvedValue(supabase);
    const sesion = "66666666-6666-4666-8666-666666666666";
    const pedir = (solicitud: string, content: string) => postChat({
      messages: [{ role: "user", content }],
      sesionId: sesion,
      solicitudId: solicitud,
    });

    expect((await finDe(await pedir("77777777-7777-4777-8777-777777777777", "primero"))).fin)
      .toEqual({ tipo: "fin", estado: "cortado" });
    expect((await finDe(await pedir("88888888-8888-4888-8888-888888888888", "segundo"))).fin)
      .toEqual({ tipo: "fin", estado: "cortado" });
    expect((await finDe(await pedir("99999999-9999-4999-8999-999999999999", "tercero"))).fin)
      .toEqual({ tipo: "fin", estado: "error" });
    expect(turnos.filter((turno) => turno.rol === "assistant")).toEqual([]);
  });

  it("si guardar_prueba falla, el turno ya escrito no se marca como historial fallido", async () => {
    createClient.mockResolvedValue(cliente({
      user: { id: "u1" },
      perfil: aviso,
      errorRpc: { guardar_prueba: { code: "40001" } },
    }));
    ejecutarPython.mockResolvedValue({
      code: 0,
      stdout: JSON.stringify({ texto: "respuesta", prueba: { revision: 1 } }),
      stderr: "",
    });
    const { crudo, fin } = await finDe(await postChat({
      messages: [{ role: "user", content: "hola" }],
    }));
    expect(fin).toEqual({ tipo: "fin", estado: "ok", persistencia: "guardada" });
    expect(crudo).toContain("No pude guardar el avance de la prueba.");
    expect(crudo).not.toContain("No se pudo guardar la respuesta en el historial.");
  });

  it("al regenerar limpia la valoración previa del turno del alumno", async () => {
    const { supabase, turnos } = memoriaTurnos();
    const preguntaId = "11111111-1111-4111-8111-111111111111";
    const sesion = "22222222-2222-4222-8222-222222222222";
    turnos.unshift({ id: preguntaId, rol: "user", texto_anonimizado: "¿Qué es un verbo?", valoracion: -1 });
    turnos.unshift({ id: "resp-1", rol: "assistant", texto_anonimizado: "Respuesta inicial", pregunta_id: preguntaId });
    createClient.mockResolvedValue(supabase);
    ejecutarPython.mockResolvedValue({
      code: 0,
      stdout: JSON.stringify({ texto: "Respuesta regenerada" }),
      stderr: "",
    });

    const { fin } = await finDe(await postChat({
      messages: [{ role: "user", content: "¿Qué es un verbo?" }],
      sesionId: sesion,
      turnoId: preguntaId,
      regenerar: true,
    }));
    expect(fin).toEqual({ tipo: "fin", estado: "ok", persistencia: "guardada" });
    expect(turnos.find((t) => t.id === preguntaId)?.valoracion).toBeNull();
  });

  it("guarda el avance y al regenerar manda solo la memoria de antes de ese turno, sin guardar otra vez", async () => {
    const { supabase, turnos } = memoriaTurnos();
    const antes = { turno: "a12345b", ejercicio: { abre: "0f", pasos: 1, errores: [{ fragmento: "correo@example.com" }] }, pendientes: [], cerradas: [] };
    const despues = { ejercicio: { abre: "0f", pasos: 2 }, antes };
    const servicio = { from: supabase.from, rpc: vi.fn(async (_nombre: string, _datos: { p_estado: unknown }) => ({ data: true, error: null })) };
    const rpcAlumno = supabase.rpc;
    createClient.mockResolvedValue({
      ...supabase,
      rpc: async (nombre: string) => nombre === "leer_prueba"
        ? { data: servicio.rpc.mock.calls.length ? { estado: servicio.rpc.mock.calls[0][1].p_estado, version: 1 } : null, error: null }
        : rpcAlumno(nombre),
    });
    crearServicio.mockReturnValue(servicio);
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "Una ayuda", prueba: { preguntas: [1], agente: despues } }), stderr: "" });
    turnos.unshift({ id: "q0", rol: "user", texto_anonimizado: "Revisa mi oración" }, { id: "r0", rol: "assistant", texto_anonimizado: "¿Qué ves?" });
    turnos.reverse();
    const cuerpo = {
      messages: [{ role: "user", content: "otra pista" }],
      sesionId: "22222222-2222-4222-8222-222222222222",
      solicitudId: "11111111-1111-4111-8111-111111111111",
    };
    await (await postChat(cuerpo)).text();
    await (await postChat({ ...cuerpo, turnoId: cuerpo.solicitudId, regenerar: true })).text();
    await (await postChat({ ...cuerpo, turnoId: cuerpo.solicitudId, regenerar: true })).text();
    const [normal, ...otras] = ejecutarPython.mock.calls.map((llamada) => JSON.parse(llamada[1] as string));
    expect(otras).toHaveLength(2);
    for (const otra of otras) {
      // Los mismos dos últimos mensajes: de ahí sale la huella con la que el motor acepta la copia.
      expect(otra.messages.slice(-2)).toEqual(normal.messages.slice(-2));
      expect(otra.messages.slice(-2)).toHaveLength(2);
      expect(otra.prueba).toEqual({ agente_antes: { ...antes, ejercicio: { ...antes.ejercicio, errores: [{ fragmento: "[correo]" }] } } });
    }
    expect(servicio.rpc).toHaveBeenCalledOnce();
  });

  it.each([
    // La mesa entera del inicio de ese turno, con su propio paso atrás: así un deshacer regenerado sigue sirviendo.
    {
      antes: { abierto: { id: "t1", puntos: [{ ayudas: 1, fallos: 0 }] }, pausa: [], explicado: [{ duda: "¿Qué es un hiato?", paginas: [13] }], antes: { abierto: null, pausa: [] } },
      despues: { id: "t1", puntos: [{ ayudas: 2, fallos: 0 }] },
    },
    { antes: { abierto: null, pausa: [] }, despues: { id: "t1", puntos: [{ ayudas: 1, fallos: 0 }] } },
  ])("al regenerar manda la mesa del tutor de antes de ese turno: %j", async ({ antes, despues }) => {
    const { supabase, turnos } = memoriaTurnos();
    const turnoId = "11111111-1111-4111-8111-111111111111";
    turnos.unshift({ id: turnoId, rol: "user", texto_anonimizado: "no sé" });
    const estado = { preguntas: [1], tutor: { version: 1, abierto: despues, pausa: [], antes, explicado: [], retos_vistos: [] } };
    createClient.mockResolvedValue({ ...supabase, rpc: async (nombre: string) => ({ data: nombre === "leer_prueba" ? { estado, version: 1 } : true, error: null }) });
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "ok" }), stderr: "" });
    await (await postChat({ messages: [{ role: "user", content: "no sé" }], sesionId: "22222222-2222-4222-8222-222222222222", turnoId, regenerar: true })).text();
    // La mesa guardada ya trae lo de ese turno: mandarla lo contaría dos veces.
    expect(JSON.parse(ejecutarPython.mock.calls[0][1] as string).prueba).toEqual({ tutor_antes: antes });
  });

  it.each([{ agente: { ejercicio: { pasos: 2 } } }, { agente: null }, { preguntas: [1] }, { tutor: { abierto: null, antes: null } }])("al regenerar con un avance sin copia no manda nada: %j", async (estado) => {
    const { supabase, turnos } = memoriaTurnos();
    const turnoId = "11111111-1111-4111-8111-111111111111";
    turnos.unshift({ id: turnoId, rol: "user", texto_anonimizado: "otra pista" });
    createClient.mockResolvedValue({ ...supabase, rpc: async (nombre: string) => ({ data: nombre === "leer_prueba" ? { estado, version: 1 } : true, error: null }) });
    ejecutarPython.mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "ok" }), stderr: "" });
    await (await postChat({ messages: [{ role: "user", content: "otra pista" }], sesionId: "22222222-2222-4222-8222-222222222222", turnoId, regenerar: true })).text();
    expect(JSON.parse(ejecutarPython.mock.calls[0][1] as string).prueba).toBeNull();
  });

  it("si falla la regeneración conserva la valoración previa del turno del alumno", async () => {
    const { supabase, turnos } = memoriaTurnos();
    const preguntaId = "11111111-1111-4111-8111-111111111111";
    const sesion = "22222222-2222-4222-8222-222222222222";
    turnos.unshift({ id: preguntaId, rol: "user", texto_anonimizado: "¿Qué es un verbo?", valoracion: -1 });
    turnos.unshift({ id: "resp-1", rol: "assistant", texto_anonimizado: "Respuesta inicial", pregunta_id: preguntaId });
    createClient.mockResolvedValue(supabase);
    ejecutarPython.mockResolvedValue({ code: 1, stdout: "", stderr: "fallo" });

    const res = await postChat({
      messages: [{ role: "user", content: "¿Qué es un verbo?" }],
      sesionId: sesion,
      turnoId: preguntaId,
      regenerar: true,
    });
    expect(res.status).toBe(500);
    expect(turnos.find((t) => t.id === preguntaId)?.valoracion).toBe(-1);
  });

  it("reenvía el adjunto al motor Python y nunca guarda base64 en Supabase turnos", async () => {
    const { supabase, turnos } = memoriaTurnos();
    const sesion = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
    const solicitud = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
    const b64 = "/9j/4AAQSkZJRgABAQAAAQABAAD/";
    createClient.mockResolvedValue(supabase);
    ejecutarPython.mockResolvedValue({
      code: 0,
      stdout: JSON.stringify({ texto: "Veo tu foto." }),
      stderr: "",
    });

    const cuerpo = {
      messages: [{ role: "user", content: "Corrige las tildes de mi correo ana@up.edu.pe" }],
      sesionId: sesion,
      solicitudId: solicitud,
      adjunto: {
        nombre: "foto.jpg",
        tipo: "imagen",
        imagenes: [{ mimeType: "image/jpeg", datosBase64: b64 }],
      },
    };
    const res = await postChat(cuerpo);
    expect(res.status).toBe(200);
    const { fin } = await finDe(res);
    expect(fin).toEqual({ tipo: "fin", estado: "ok", persistencia: "guardada" });

    // El motor Python recibe el adjunto completo.
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.adjunto).toEqual(cuerpo.adjunto);

    // Supabase solo guarda el resumen anonimizado, nunca el base64.
    const turnoUsuario = turnos.find((t) => t.rol === "user");
    expect(turnoUsuario?.texto_anonimizado).toBe("[Adjunto: foto.jpg]\nCorrige las tildes de mi correo [correo]");
    expect(turnoUsuario?.texto_anonimizado).not.toContain(b64);

    // Un reintento con el mismo solicitudId y adjunto reutiliza el turno sin duplicar.
    const reintento = await postChat(cuerpo);
    expect(reintento.status).toBe(200);
    expect(turnos.filter((t) => t.rol === "user")).toHaveLength(1);
  });

  // Lo que se intenta guardar de una respuesta, en orden. `faltan` son columnas que la base todavía no tiene.
  async function respuestasGuardadas(faltan: string[] = []) {
    const { supabase } = memoriaTurnos();
    const intentos: Record<string, unknown>[] = [];
    const insert = async (fila: Record<string, unknown>) => {
      if (fila.rol !== "assistant") return { error: null };
      intentos.push(fila);
      return { error: faltan.some((columna) => columna in fila) ? { code: "PGRST204" } : null };
    };
    createClient.mockResolvedValue({ ...supabase, from: (tabla: string) => tabla === "turnos" ? { ...supabase.from(tabla), insert } : supabase.from(tabla) });
    const { fin } = await finDe(await postChat({ messages: [{ role: "user", content: "¿Qué es un verbo?" }] }));
    expect(fin).toMatchObject({ estado: "ok", persistencia: "guardada" });
    return intentos;
  }

  it("guarda con qué versión de EDÜKA se dio la respuesta", async () => {
    vi.stubEnv("RENDER_GIT_COMMIT", "0123456789abcdef");
    vi.stubEnv("PLUMA_FLUJO", "v2");
    expect(await respuestasGuardadas()).toEqual([expect.objectContaining({ version: "0123456 v2" })]);
    vi.unstubAllEnvs();
  });

  it("fuera de Render la versión queda vacía", async () => {
    vi.stubEnv("RENDER_GIT_COMMIT", undefined);
    vi.stubEnv("PLUMA_FLUJO", undefined);
    expect(await respuestasGuardadas()).toEqual([expect.objectContaining({ version: null })]);
    vi.unstubAllEnvs();
  });

  it("si la base no tiene la columna version, guarda la respuesta sin ella y sin perder lo demás", async () => {
    const intentos = await respuestasGuardadas(["version"]);
    expect(intentos).toHaveLength(2);
    expect(intentos[1]).not.toHaveProperty("version");
    expect(intentos[1]).toHaveProperty("pregunta_id");
  });

  it("rechaza un adjunto inválido antes de consultar Supabase", async () => {
    const res = await postChat({
      messages: [{ role: "user", content: "Revisa" }],
      adjunto: { nombre: "vacio.pdf", tipo: "pdf" },
    });
    expect(res.status).toBe(400);
    expect(createClient).not.toHaveBeenCalled();
  });
});
