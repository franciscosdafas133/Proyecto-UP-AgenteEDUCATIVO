import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";

const tomarCupo = vi.fn<(usuario?: string) => boolean>(() => true);
const soltarCupo = vi.fn<(usuario?: string) => void>();
const ejecutarPython = vi.fn();
const createClient = vi.fn();

vi.mock("@/lib/pluma-proceso", async () => ({
  cupoChat: (await import("@/lib/pruebas/cupo")).cupoFalso(
    (usuario) => tomarCupo(usuario),
    (usuario) => soltarCupo(usuario),
  ),
  ejecutarPython: (...args: unknown[]) => ejecutarPython(...args),
  mensajeAlumno: () => "EDÜKA no pudo responder. Inténtalo otra vez.",
}));
vi.mock("@/lib/supabase/server", () => ({ createClient: () => createClient() }));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => null }));
vi.mock("@/lib/pluma-servicio", () => ({ usarServidor: () => false, abrirFlujo: vi.fn() }));

const PASO_MS = 100;
const SESION = "11111111-1111-4111-8111-111111111111";
const TURNO_PREVIO = "22222222-2222-4222-8222-222222222222";
const SOLICITUD = "33333333-3333-4333-8333-333333333333";

const AVISO_VIGENTE = {
  consentimiento_en: "2026-12-02T00:00:00Z",
  consentimiento_version: VERSION_AVISO,
  rol: "alumno",
  es_demo: false,
};

function tokenConSub(sub: string) {
  const carga = Buffer.from(JSON.stringify({ sub })).toString("base64url");
  return `eyJhbGciOiJIUzI1NiJ9.${carga}.firma`;
}

function sesionConSub(sub: string) {
  return { data: { session: { access_token: tokenConSub(sub) } }, error: null };
}

function diferida<T>() {
  let resolver!: (valor: T) => void;
  let rechazar!: (error: unknown) => void;
  const promesa = new Promise<T>((ok, mal) => {
    resolver = ok;
    rechazar = mal;
  });
  return { promesa, resolver, rechazar };
}

// Simula un builder perezoso de Supabase: la espera de PASO_MS solo arranca al invocar .then().
function demorada<T>(valor: () => T, alIniciar?: () => void): PromiseLike<T> {
  let iniciada: Promise<T> | null = null;
  return {
    then(ok, mal) {
      if (!iniciada) {
        alIniciar?.();
        iniciada = new Promise<T>((resolve, reject) => {
          setTimeout(() => {
            try {
              resolve(valor());
            } catch (error) {
              reject(error);
            }
          }, PASO_MS);
        });
      }
      return iniciada.then(ok, mal);
    },
  };
}

type OpcionesReloj = {
  sesionLocal?: unknown;
  userId?: string | null;
  propia?: boolean;
  turnos?: { id: string; rol: string; texto_anonimizado: string }[];
  prueba?: unknown;
};

function clienteConReloj(opciones: OpcionesReloj = {}) {
  const inicios: { op: string; t: number }[] = [];
  const escrituras: { tabla: string; fila: Record<string, unknown> }[] = [];
  const reservas: number[] = [];
  let lecturasPerfil = 0;

  const registrar = (op: string) => () => {
    inicios.push({ op, t: Date.now() });
  };

  const turnosIniciales = opciones.turnos ?? [
    { id: "a1", rol: "assistant", texto_anonimizado: "Respuesta previa" },
    { id: TURNO_PREVIO, rol: "user", texto_anonimizado: "Pregunta previa" },
  ];

  const supabase = {
    auth: {
      getSession: async () => ("sesionLocal" in opciones ? opciones.sesionLocal : sesionConSub("u1")),
      getUser: () => demorada(
        () => ({ data: { user: opciones.userId === null ? null : { id: opciones.userId ?? "u1" } }, error: null }),
        registrar("getUser"),
      ),
    },
    from: (tabla: string) => {
      const filtros: Record<string, unknown> = {};
      const nodo = {
        select: () => nodo,
        eq: (col: string, val: unknown) => {
          filtros[col] = val;
          return nodo;
        },
        order: () => nodo,
        limit: () => nodo,
        maybeSingle: () => {
          if (tabla === "perfiles") {
            return demorada(() => {
              lecturasPerfil += 1;
              return { data: AVISO_VIGENTE, error: null };
            }, registrar("perfiles"));
          }
          if (tabla === "cursos") {
            return demorada(() => ({ data: { id: "curso-1" }, error: null }), registrar("cursos"));
          }
          if (tabla === "sesiones") {
            return demorada(
              () => ({ data: opciones.propia === false ? null : { id: SESION }, error: null }),
              registrar("sesiones"),
            );
          }
          return demorada(() => ({ data: null, error: null }), registrar(tabla));
        },
        insert: (fila: Record<string, unknown>) => demorada(() => {
          escrituras.push({ tabla, fila });
          return { data: null, error: null };
        }, registrar(`${tabla}.insert`)),
        update: () => ({
          eq: () => demorada(() => ({ error: null }), registrar(`${tabla}.update`)),
        }),
        then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) => demorada(
          () => ({ data: turnosIniciales.map((f) => ({ ...f })), error: null }),
          registrar(`${tabla}.select`),
        ).then(ok, mal),
      };
      return nodo;
    },
    rpc: (nombre: string) => demorada(() => {
      if (nombre === "reservar_uso") {
        reservas.push(Date.now());
        return { data: true, error: null };
      }
      if (nombre === "leer_prueba") return { data: opciones.prueba ?? null, error: null };
      return { data: null, error: null };
    }, registrar(`rpc:${nombre}`)),
  };

  return { supabase, inicios, escrituras, reservas, lecturasPerfil: () => lecturasPerfil };
}

async function medirEsperas(cuerpo: Record<string, unknown>) {
  let instanteMotor: number | null = null;
  ejecutarPython.mockImplementation(async () => {
    instanteMotor = Date.now();
    return { code: 0, stdout: JSON.stringify({ texto: "respuesta" }), stderr: "" };
  });
  const inicio = Date.now();
  const { POST } = await import("./route");
  let res: Response | null = null;
  const respuestaP = POST(new Request("https://pluma.local/api/chat", {
    method: "POST",
    body: JSON.stringify(cuerpo),
  })).then((r) => {
    res = r;
    return r;
  });
  for (let i = 0; i < 20 && !res; i += 1) {
    await vi.advanceTimersByTimeAsync(PASO_MS);
  }
  const respuesta = await respuestaP;
  await respuesta.text();
  return {
    status: respuesta.status,
    esperas: instanteMotor === null ? -1 : Math.round((instanteMotor - inicio) / PASO_MS),
  };
}

describe("POST /api/chat: esperas seguidas a la base", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(0);
    tomarCupo.mockReset().mockReturnValue(true);
    soltarCupo.mockReset();
    ejecutarPython.mockReset().mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "respuesta" }), stderr: "" });
    createClient.mockReset();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("en conversación existente hace 4 esperas seguidas antes del motor (al menos 3 menos que las 9 previas)", async () => {
    const doble = clienteConReloj();
    createClient.mockResolvedValue(doble.supabase);

    const { status, esperas } = await medirEsperas({
      sesionId: SESION,
      messages: [{ role: "user", content: "¿Cómo se tilda «más»?" }],
    });

    expect(status).toBe(200);
    expect(esperas).toBeLessThanOrEqual(6);
    expect(esperas).toBe(4);
    expect(doble.lecturasPerfil()).toBe(1);
    expect(doble.reservas).toHaveLength(1);

    // Ola 1: getUser, perfiles, cursos y sesiones salen a la vez en t=0.
    const ola1 = doble.inicios.filter((i) => i.t === 0).map((i) => i.op);
    expect(ola1).toEqual(expect.arrayContaining(["getUser", "perfiles", "cursos", "sesiones"]));
    // reservar_uso y leer_prueba salen juntos en la misma ola.
    const tReserva = doble.inicios.find((i) => i.op === "rpc:reservar_uso")?.t;
    const tPrueba = doble.inicios.find((i) => i.op === "rpc:leer_prueba")?.t;
    expect(tReserva).toBeDefined();
    expect(tPrueba).toBe(tReserva);

    // El historial que llega al motor mantiene el orden cronológico exacto.
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.messages).toEqual([
      { role: "user", content: "Pregunta previa" },
      { role: "assistant", content: "Respuesta previa" },
      { role: "user", content: "¿Cómo se tilda «más»?" },
    ]);
  });

  it("en conversación nueva hace 5 esperas seguidas (5 menos que las 10 previas)", async () => {
    const doble = clienteConReloj({ propia: false, turnos: [] });
    createClient.mockResolvedValue(doble.supabase);

    const { status, esperas } = await medirEsperas({
      sesionId: SESION,
      messages: [{ role: "user", content: "Primera pregunta" }],
    });

    expect(status).toBe(200);
    expect(esperas).toBe(5);
    expect(doble.escrituras.map((e) => e.tabla)).toEqual(["sesiones", "turnos", "turnos"]);
    expect(doble.reservas).toHaveLength(1);
  });

  it("al regenerar hace 3 esperas seguidas (5 menos que las 8 previas) y conserva el historial", async () => {
    const doble = clienteConReloj();
    createClient.mockResolvedValue(doble.supabase);

    const { status, esperas } = await medirEsperas({
      sesionId: SESION,
      turnoId: TURNO_PREVIO,
      regenerar: true,
      messages: [{ role: "user", content: "Pregunta previa" }],
    });

    expect(status).toBe(200);
    expect(esperas).toBe(3);
    expect(doble.reservas).toHaveLength(1);
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.messages).toEqual([{ role: "user", content: "Pregunta previa" }]);
  });

  it.each([
    ["sin sesión local", { data: { session: null }, error: null }],
    ["access_token ilegible", { data: { session: { access_token: "no-es-jwt" } }, error: null }],
  ])("con %s no adelanta antes de getUser y aun así baja a 5 esperas seguidas", async (_caso, sesionLocal) => {
    const doble = clienteConReloj({ sesionLocal });
    createClient.mockResolvedValue(doble.supabase);

    const { status, esperas } = await medirEsperas({
      sesionId: SESION,
      messages: [{ role: "user", content: "Hola" }],
    });

    expect(status).toBe(200);
    expect(esperas).toBe(5);
    expect(doble.inicios.filter((i) => i.t === 0).map((i) => i.op)).toEqual(["getUser"]);
  });
});

describe("POST /api/chat: cuidados de seguridad, cupo, historial y promesas", () => {
  const sinCapturar: unknown[] = [];
  const alRechazar = (motivo: unknown) => {
    sinCapturar.push(motivo);
  };

  beforeEach(() => {
    sinCapturar.length = 0;
    process.on("unhandledRejection", alRechazar);
    vi.spyOn(console, "error").mockImplementation(() => {});
    tomarCupo.mockReset().mockReturnValue(true);
    soltarCupo.mockReset();
    ejecutarPython.mockReset().mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "respuesta" }), stderr: "" });
    createClient.mockReset();
  });

  afterEach(async () => {
    await new Promise((r) => setTimeout(r, 0));
    process.off("unhandledRejection", alRechazar);
    vi.restoreAllMocks();
    expect(sinCapturar).toHaveLength(0);
  });

  it("toma el adelanto de sub en access_token sin leer session.user", async () => {
    let leyoUser = false;
    const sesion = sesionConSub("u1");
    Object.defineProperty(sesion.data.session, "user", {
      get() {
        leyoUser = true;
        return { id: "u1" };
      },
    });
    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesion,
        getUser: async () => ({ data: { user: { id: "u1" } }, error: null }),
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: async () => {
            if (tabla === "perfiles") return { data: AVISO_VIGENTE, error: null };
            if (tabla === "cursos") return { data: { id: "c1" }, error: null };
            return { data: { id: SESION }, error: null };
          },
          insert: async () => ({ error: null }),
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
            Promise.resolve({ data: [], error: null }).then(ok, mal),
        };
        return nodo;
      },
      rpc: async (nombre: string) => ({ data: nombre === "reservar_uso" ? true : null, error: null }),
    });

    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(200);
    expect(leyoUser).toBe(false);
  });

  it("no escribe ni reserva cupo mientras getUser está pendiente y descarta si falla con 401", async () => {
    const auth = diferida<unknown>();
    const perfil = diferida<unknown>();
    const curso = diferida<unknown>();
    const sesion = diferida<unknown>();
    const escrituras: string[] = [];
    const rpcs: string[] = [];

    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: () => auth.promesa,
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: () => {
            if (tabla === "perfiles") return perfil.promesa;
            if (tabla === "cursos") return curso.promesa;
            return sesion.promesa;
          },
          insert: async () => {
            escrituras.push(tabla);
            return { error: null };
          },
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
            Promise.resolve({ data: [], error: null }).then(ok, mal),
        };
        return nodo;
      },
      rpc: async (nombre: string) => {
        rpcs.push(nombre);
        return { data: true, error: null };
      },
    });

    const { POST } = await import("./route");
    const respuestaP = POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));

    // Aunque perfil, curso y sesion terminen primero, nada se escribe ni se reserva.
    perfil.resolver({ data: AVISO_VIGENTE, error: null });
    curso.resolver({ data: { id: "c1" }, error: null });
    sesion.resolver({ data: null, error: null });
    await new Promise((r) => setTimeout(r, 0));
    expect(escrituras).toEqual([]);
    expect(rpcs).toEqual([]);
    expect(tomarCupo).not.toHaveBeenCalled();
    expect(ejecutarPython).not.toHaveBeenCalled();

    auth.resolver({ data: { user: null }, error: { message: "expired" } });
    const res = await respuestaP;
    expect(res.status).toBe(401);
    expect(escrituras).toEqual([]);
    expect(rpcs).toEqual([]);
  });

  it("si el sub local no coincide con user.id descarta lo adelantado y valida con el usuario confirmado", async () => {
    const usuariosPerfil: string[] = [];
    const usuariosSesion: string[] = [];
    const rpcs: string[] = [];

    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("otro"),
        getUser: async () => ({ data: { user: { id: "real" } }, error: null }),
      },
      from: (tabla: string) => {
        const filtros: Record<string, unknown> = {};
        const nodo = {
          select: () => nodo,
          eq: (col: string, val: unknown) => {
            filtros[col] = val;
            return nodo;
          },
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: () => {
            if (tabla === "perfiles") {
              usuariosPerfil.push(String(filtros.user_id));
              return filtros.user_id === "otro"
                ? Promise.resolve({ data: AVISO_VIGENTE, error: null })
                : Promise.resolve({ data: { ...AVISO_VIGENTE, consentimiento_en: null }, error: null });
            }
            if (tabla === "sesiones") {
              usuariosSesion.push(String(filtros.user_id));
              return filtros.user_id === "otro"
                ? Promise.reject(new Error("fallo adelanto"))
                : Promise.resolve({ data: { id: SESION }, error: null });
            }
            return Promise.resolve({ data: { id: "c1" }, error: null });
          },
          insert: async () => ({ error: null }),
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
            Promise.resolve({ data: [], error: null }).then(ok, mal),
        };
        return nodo;
      },
      rpc: async (nombre: string) => {
        rpcs.push(nombre);
        return { data: true, error: null };
      },
    });

    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res.status).toBe(403);
    expect(await res.json()).toEqual({ error: "aviso" });
    expect(usuariosPerfil).toEqual(["otro", "real"]);
    expect(usuariosSesion).toEqual(["otro", "real"]);
    expect(rpcs).toEqual([]);
    expect(ejecutarPython).not.toHaveBeenCalled();
  });

  it("no gasta cupo en ningún rechazo previo a reservar_uso", async () => {
    const casos: {
      nombre: string;
      status: number;
      cuerpo?: Record<string, unknown>;
      cupoInstancia?: boolean;
      user?: { id: string } | null;
      perfil?: { data: unknown; error: { code: string } | null };
      curso?: { data: unknown; error: { code: string } | null };
      sesion?: { data: unknown; error: { code: string } | null };
      errorInsertSesion?: { code: string } | null;
      turnos?: { data: unknown; error: { code: string } | null };
    }[] = [
      { nombre: "sin usuario", status: 401, user: null },
      { nombre: "sin aviso", status: 403, perfil: { data: { ...AVISO_VIGENTE, consentimiento_en: null }, error: null } },
      { nombre: "error perfil", status: 503, perfil: { data: null, error: { code: "57014" } } },
      { nombre: "sin turno de instancia", status: 429, cupoInstancia: false },
      { nombre: "sin curso", status: 500, curso: { data: null, error: null } },
      { nombre: "error leer sesion", status: 500, sesion: { data: null, error: { code: "57014" } } },
      { nombre: "sesion ajena (23505)", status: 500, sesion: { data: null, error: null }, errorInsertSesion: { code: "23505" } },
      { nombre: "error historial", status: 500, turnos: { data: null, error: { code: "57014" } } },
      {
        nombre: "regenerar sin turno coincidente",
        status: 400,
        cuerpo: { sesionId: SESION, regenerar: true, turnoId: TURNO_PREVIO, messages: [{ role: "user", content: "hola" }] },
        turnos: { data: [], error: null },
      },
      {
        nombre: "pregunta distinta a la guardada",
        status: 409,
        cuerpo: { sesionId: SESION, solicitudId: TURNO_PREVIO, messages: [{ role: "user", content: "otra" }] },
        turnos: { data: [{ id: TURNO_PREVIO, rol: "user", texto_anonimizado: "original" }], error: null },
      },
    ];

    const { POST } = await import("./route");
    for (const caso of casos) {
      tomarCupo.mockReturnValue(caso.cupoInstancia ?? true);
      const rpcs: string[] = [];
      createClient.mockResolvedValue({
        auth: {
          getSession: async () => sesionConSub("u1"),
          getUser: async () => ({ data: { user: "user" in caso ? caso.user : { id: "u1" } }, error: null }),
        },
        from: (tabla: string) => {
          const nodo = {
            select: () => nodo,
            eq: () => nodo,
            order: () => nodo,
            limit: () => nodo,
            maybeSingle: async () => {
              if (tabla === "perfiles") return caso.perfil ?? { data: AVISO_VIGENTE, error: null };
              if (tabla === "cursos") return caso.curso ?? { data: { id: "c1" }, error: null };
              return caso.sesion ?? { data: { id: SESION }, error: null };
            },
            insert: async () => ({ error: tabla === "sesiones" ? (caso.errorInsertSesion ?? null) : null }),
            then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
              Promise.resolve(caso.turnos ?? { data: [], error: null }).then(ok, mal),
          };
          return nodo;
        },
        rpc: async (nombre: string) => {
          rpcs.push(nombre);
          return { data: true, error: null };
        },
      });

      const res = await POST(new Request("https://pluma.local/api/chat", {
        method: "POST",
        body: JSON.stringify(caso.cuerpo ?? { sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
      }));
      expect(res.status, caso.nombre).toBe(caso.status);
      expect(rpcs, caso.nombre).toEqual([]);
      expect(ejecutarPython, caso.nombre).not.toHaveBeenCalled();
    }
  });

  it("con dos pedidos a la vez (23505 al guardar la pregunta) mantiene el historial exacto sin duplicar", async () => {
    const turnosBase = [
      { id: "a1", rol: "assistant", texto_anonimizado: "Respuesta 1" },
      { id: TURNO_PREVIO, rol: "user", texto_anonimizado: "Pregunta 1" },
    ];
    let lecturasHistorial = 0;

    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: async () => ({ data: { user: { id: "u1" } }, error: null }),
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: async () => {
            if (tabla === "perfiles") return { data: AVISO_VIGENTE, error: null };
            if (tabla === "cursos") return { data: { id: "c1" }, error: null };
            return { data: { id: SESION }, error: null };
          },
          insert: async (fila: { rol?: string }) => {
            // Otro pedido simultáneo ya insertó la pregunta antes que este.
            if (tabla === "turnos" && fila.rol === "user") return { error: { code: "23505" } };
            return { error: null };
          },
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) => {
            lecturasHistorial += 1;
            const datos = lecturasHistorial === 1
              ? turnosBase
              : [{ id: SOLICITUD, rol: "user", texto_anonimizado: "Pregunta 2" }, ...turnosBase];
            return Promise.resolve({ data: datos, error: null }).then(ok, mal);
          },
        };
        return nodo;
      },
      rpc: async (nombre: string) => ({ data: nombre === "reservar_uso" ? true : null, error: null }),
    });

    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({
        sesionId: SESION,
        solicitudId: SOLICITUD,
        messages: [{ role: "user", content: "Pregunta 2" }],
      }),
    }));
    expect(res.status).toBe(200);
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.messages).toEqual([
      { role: "user", content: "Pregunta 1" },
      { role: "assistant", content: "Respuesta 1" },
      { role: "user", content: "Pregunta 2" },
    ]);
  });

  it("lee el historial después de obtener el turno para ver respuestas recién guardadas por otro pedido", async () => {
    const auth = diferida<unknown>();
    const turnos: { id: string; rol: string; texto_anonimizado: string }[] = [
      { id: TURNO_PREVIO, rol: "user", texto_anonimizado: "Pregunta 1" },
    ];

    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: () => auth.promesa,
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: async () => {
            if (tabla === "perfiles") return { data: AVISO_VIGENTE, error: null };
            if (tabla === "cursos") return { data: { id: "c1" }, error: null };
            return { data: { id: SESION }, error: null };
          },
          insert: async () => ({ error: null }),
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
            Promise.resolve({ data: [...turnos], error: null }).then(ok, mal),
        };
        return nodo;
      },
      rpc: async (nombre: string) => ({ data: nombre === "reservar_uso" ? true : null, error: null }),
    });

    const { POST } = await import("./route");
    const respuestaP = POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "Pregunta 2" }] }),
    }));

    // Un pedido anterior termina de guardar su respuesta mientras este aún espera getUser.
    await new Promise((r) => setTimeout(r, 0));
    turnos.unshift({ id: "a1", rol: "assistant", texto_anonimizado: "Respuesta recién guardada" });
    auth.resolver({ data: { user: { id: "u1" } }, error: null });

    const res = await respuestaP;
    expect(res.status).toBe(200);
    const enviado = JSON.parse(String(ejecutarPython.mock.calls[0][1]));
    expect(enviado.messages).toEqual([
      { role: "user", content: "Pregunta 1" },
      { role: "assistant", content: "Respuesta recién guardada" },
      { role: "user", content: "Pregunta 2" },
    ]);
  });

  it("fallos en consultas adelantadas nunca dejan promesas sin atender", async () => {
    const { POST } = await import("./route");

    // 1) getUser rechaza -> perfiles, cursos y sesiones adelantados rechazan después -> 401 sin rechazo suelto.
    const p1 = diferida<unknown>();
    const c1 = diferida<unknown>();
    const s1 = diferida<unknown>();
    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: () => Promise.reject(new Error("auth caída")),
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          limit: () => nodo,
          maybeSingle: () => (tabla === "perfiles" ? p1.promesa : tabla === "cursos" ? c1.promesa : s1.promesa),
        };
        return nodo;
      },
      rpc: vi.fn(),
    });
    const res401 = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res401.status).toBe(401);
    p1.rechazar(new Error("fallo perfil"));
    c1.rechazar(new Error("fallo curso"));
    s1.rechazar(new Error("fallo sesion"));

    // 2) aviso 403 -> cursos y sesiones adelantados rechazan -> 403 sin rechazo suelto.
    const c2 = diferida<unknown>();
    const s2 = diferida<unknown>();
    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: async () => ({ data: { user: { id: "u1" } }, error: null }),
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          limit: () => nodo,
          maybeSingle: () => (tabla === "perfiles"
            ? Promise.resolve({ data: { ...AVISO_VIGENTE, consentimiento_en: null }, error: null })
            : tabla === "cursos" ? c2.promesa : s2.promesa),
        };
        return nodo;
      },
      rpc: vi.fn(),
    });
    const res403 = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res403.status).toBe(403);
    c2.rechazar(new Error("fallo curso"));
    s2.rechazar(new Error("fallo sesion"));

    // 3) reservar_uso devuelve false (429) -> leer_prueba adelantada rechaza -> 429 sin rechazo suelto.
    const prueba = diferida<unknown>();
    createClient.mockResolvedValue({
      auth: {
        getSession: async () => sesionConSub("u1"),
        getUser: async () => ({ data: { user: { id: "u1" } }, error: null }),
      },
      from: (tabla: string) => {
        const nodo = {
          select: () => nodo,
          eq: () => nodo,
          order: () => nodo,
          limit: () => nodo,
          maybeSingle: async () => (tabla === "perfiles"
            ? { data: AVISO_VIGENTE, error: null }
            : tabla === "cursos" ? { data: { id: "c1" }, error: null } : { data: { id: SESION }, error: null }),
          then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
            Promise.resolve({ data: [], error: null }).then(ok, mal),
        };
        return nodo;
      },
      rpc: (nombre: string) => (nombre === "reservar_uso"
        ? Promise.resolve({ data: false, error: null })
        : prueba.promesa),
    });
    const res429 = await POST(new Request("https://pluma.local/api/chat", {
      method: "POST",
      body: JSON.stringify({ sesionId: SESION, messages: [{ role: "user", content: "hola" }] }),
    }));
    expect(res429.status).toBe(429);
    prueba.rechazar(new Error("fallo leer_prueba"));

    await new Promise((r) => setTimeout(r, 0));
  });
});
