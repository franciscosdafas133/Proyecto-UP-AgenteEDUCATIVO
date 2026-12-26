import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GRACIA_ENTREGA_MS } from "@/lib/quiz-practico";

const pedirJSON = vi.fn();
let intento: Record<string, unknown>;
const guardados: Record<string, unknown>[] = [];
const filtrosGuardados: Record<string, unknown>[] = [];
let cupoHora = true;
let cupoInstancia = true;
const reservas: string[] = [];
let duenoQuiz = "alumno";
let llamadasSesion = 0;

function sesionConSub(sub: string) {
  const carga = Buffer.from(JSON.stringify({ sub })).toString("base64url");
  return { data: { session: { access_token: `eyJhbGciOiJIUzI1NiJ9.${carga}.firma` } }, error: null };
}

let obtenerSesion = async (): Promise<unknown> => sesionConSub("alumno");
let obtenerUsuario = async (): Promise<unknown> => ({ data: { user: { id: "alumno" } }, error: null });
let revisarAviso = async (_userId: string): Promise<Response | null> => null;
let leerQuiz: ((filtros: Record<string, unknown>) => PromiseLike<unknown>) | null = null;

function restaurarLecturas() {
  duenoQuiz = "alumno";
  llamadasSesion = 0;
  obtenerSesion = async () => sesionConSub("alumno");
  obtenerUsuario = async () => ({ data: { user: { id: "alumno" } }, error: null });
  revisarAviso = async () => null;
  leerQuiz = null;
}

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));

vi.mock("@/lib/practica", async () => ({
  cupoPractica: (await import("@/lib/pruebas/cupo")).cupoFalso(() => cupoInstancia),
}));

vi.mock("@/lib/aviso", () => ({
  exigirAviso: (_supabase: unknown, userId: string) => revisarAviso(userId),
}));

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: {
      getSession: () => {
        llamadasSesion += 1;
        return obtenerSesion();
      },
      getUser: () => obtenerUsuario(),
    },
    rpc: async (nombre: string) => {
      reservas.push(nombre);
      return { data: cupoHora, error: null };
    },
    from: () => consulta(() => ({ data: { id: "curso" }, error: null })),
  }),
}));

function consulta(resultado: (filtros: Record<string, unknown>) => unknown) {
  const filtros: Record<string, unknown> = {};
  const nodo = {
    select: () => nodo,
    eq: (columna: string, valor: unknown) => {
      filtros[columna] = valor;
      return nodo;
    },
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: () => {
      const salida = resultado(filtros);
      return salida && typeof (salida as PromiseLike<unknown>).then === "function"
        ? salida
        : Promise.resolve(salida);
    },
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve({ data: [intento], error: null }).then(ok, mal),
  };
  return nodo;
}

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      select: () => consulta((filtros) => {
        if (leerQuiz) return leerQuiz(filtros);
        if (filtros.user_id && filtros.user_id !== duenoQuiz) return { data: null, error: null };
        return { data: intento, error: null };
      }),
      update: (fila: Record<string, unknown>) => consulta((filtros) => {
        filtrosGuardados.push({ ...filtros });
        if (filtros.id !== intento.id || filtros.user_id !== duenoQuiz || filtros.version !== intento.version) {
          return { data: null, error: null };
        }
        guardados.push(fila);
        intento = {
          ...intento,
          estado: fila.estado ?? intento.estado,
          version: typeof fila.version === "number" ? fila.version : intento.version,
        };
        return { data: { id: ID }, error: null };
      }),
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
    filtrosGuardados.length = 0;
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

  it.each([
    ["dentro de la gracia", 2_000, false],
    ["en el límite exacto", GRACIA_ENTREGA_MS, false],
    ["pasada la gracia", GRACIA_ENTREGA_MS + 1, true],
  ])("abrir un quiz vencido %s", async (_, tarde, cierra) => {
    vi.useFakeTimers({ toFake: ["Date"] });
    try {
      const finaliza = Date.now() - tarde;
      intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(finaliza) };
      const { POST } = await import("./route");
      const res = await POST(new Request("http://localhost/api/quiz", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ accion: "abrir", id: ID }),
      }));
      expect(res.status).toBe(200);
      const vista = await res.json();
      expect(vista).toMatchObject({ entregado: cierra, finaliza: cierra ? null : finaliza });
      expect(guardados.length > 0).toBe(cierra);
      expect(pedirJSON.mock.calls.length > 0).toBe(cierra);
      // La última respuesta entra si el quiz sigue abierto; si se cerró, vale lo guardado.
      const entrega = await POST(entregar("exámenes"));
      expect(entrega.status).toBe(200);
      expect((await entrega.json()).respuestas).toEqual({ i1: { "0": cierra ? "" : "exámenes" } });
    } finally {
      vi.useRealTimers();
    }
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

function diferida<T>() {
  let resolver!: (valor: T) => void;
  let rechazar!: (error: unknown) => void;
  const promesa = new Promise<T>((ok, mal) => {
    resolver = ok;
    rechazar = mal;
  });
  return { promesa, resolver, rechazar };
}

function borrador(respuesta = "exámenes") {
  return new Request("http://localhost/api/quiz", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ accion: "borrador", id: ID, respuestas: { i1: { "0": respuesta } }, posicion: 0, version: 1 }),
  });
}

describe("POST /api/quiz con lecturas en paralelo", () => {
  const sinCapturar: unknown[] = [];
  const alRechazar = (motivo: unknown) => { sinCapturar.push(motivo); };

  beforeEach(() => {
    restaurarLecturas();
    guardados.length = 0;
    filtrosGuardados.length = 0;
    cupoHora = true;
    cupoInstancia = true;
    reservas.length = 0;
    sinCapturar.length = 0;
    process.env.QUIZ_CLAVE_RESPUESTAS = "clave-de-prueba-quiz";
    pedirJSON.mockReset().mockResolvedValue({ ok: true, resultados: [] });
    intento = { id: ID, titulo: "Quiz", version: 1, estado: estado(Date.now() + 60_000) };
    process.on("unhandledRejection", alRechazar);
  });

  afterEach(async () => {
    await new Promise((r) => setTimeout(r, 0));
    process.off("unhandledRejection", alRechazar);
    restaurarLecturas();
    expect(sinCapturar).toHaveLength(0);
  });

  it("lanza getUser, aviso y lectura del quiz a la vez y no guarda ni responde antes de getUser", async () => {
    const auth = diferida<unknown>();
    const aviso = diferida<Response | null>();
    const quiz = diferida<unknown>();
    let enCurso = 0;
    let avisoUser = "";
    let filtrosQuiz: Record<string, unknown> = {};
    let thenLlamado = false;

    obtenerUsuario = () => {
      enCurso += 1;
      return auth.promesa;
    };
    revisarAviso = (userId) => {
      enCurso += 1;
      avisoUser = userId;
      return aviso.promesa;
    };
    // Simula un builder perezoso de Supabase: la consulta solo arranca cuando alguien invoca .then().
    leerQuiz = (filtros) => {
      filtrosQuiz = { ...filtros };
      return {
        then: (ok, mal) => {
          thenLlamado = true;
          enCurso += 1;
          return quiz.promesa.then(ok, mal);
        },
      };
    };

    const { POST } = await import("./route");
    let resuelto = false;
    const respuestaP = POST(borrador("exámenes")).then((res) => {
      resuelto = true;
      return res;
    });

    await new Promise((r) => setTimeout(r, 0));
    expect(enCurso).toBe(3);
    expect(thenLlamado).toBe(true);
    expect(avisoUser).toBe("alumno");
    expect(filtrosQuiz).toMatchObject({ id: ID, user_id: "alumno" });

    // Aunque aviso y quiz terminen primero, no guarda ni responde hasta que getUser confirme.
    aviso.resolver(null);
    quiz.resolver({ data: intento, error: null });
    await new Promise((r) => setTimeout(r, 0));
    expect(guardados).toHaveLength(0);
    expect(resuelto).toBe(false);

    auth.resolver({ data: { user: { id: "alumno" } }, error: null });
    const res = await respuestaP;
    expect(res.status).toBe(200);
    expect(guardados).toHaveLength(1);
    expect(filtrosGuardados).toEqual([{ id: ID, user_id: "alumno", version: 1 }]);
    expect((await res.json()).respuestas).toEqual({ i1: { "0": "exámenes" } });
  });

  it("toma el adelanto del sub de access_token sin leer session.user", async () => {
    let leyoUser = false;
    const sesion = sesionConSub("alumno");
    Object.defineProperty(sesion.data.session, "user", {
      get() {
        leyoUser = true;
        return { id: "alumno" };
      },
    });
    obtenerSesion = async () => sesion;
    const avisos: string[] = [];
    revisarAviso = async (userId) => {
      avisos.push(userId);
      return null;
    };

    const { POST } = await import("./route");
    const res = await POST(borrador("exámenes"));
    expect(res.status).toBe(200);
    expect(leyoUser).toBe(false);
    expect(avisos).toEqual(["alumno"]);
    expect(filtrosGuardados).toEqual([{ id: ID, user_id: "alumno", version: 1 }]);
  });

  it.each([
    "no-es-jwt",
    "a.no-json.c",
    `a.${Buffer.from(JSON.stringify({ sub: "" })).toString("base64url")}.c`,
    `a.${Buffer.from(JSON.stringify({})).toString("base64url")}.c`,
  ])("con access_token ilegible (%s) sigue en orden como sin sesión local sin lanzar error", async (token) => {
    obtenerSesion = async () => ({ data: { session: { access_token: token } }, error: null });
    const orden: string[] = [];
    const auth = diferida<unknown>();
    const aviso = diferida<Response | null>();
    obtenerUsuario = () => { orden.push("getUser"); return auth.promesa; };
    revisarAviso = () => { orden.push("aviso"); return aviso.promesa; };
    leerQuiz = async () => { orden.push("quiz"); return { data: intento, error: null }; };

    const { POST } = await import("./route");
    const respuestaP = POST(borrador("exámenes"));

    await new Promise((r) => setTimeout(r, 0));
    expect(orden).toEqual(["getUser"]);

    auth.resolver({ data: { user: { id: "alumno" } }, error: null });
    await new Promise((r) => setTimeout(r, 0));
    expect(orden).toEqual(["getUser", "aviso"]);

    aviso.resolver(null);
    const res = await respuestaP;
    expect(res.status).toBe(200);
    expect(orden).toEqual(["getUser", "aviso", "quiz"]);
  });

  it("al entregar no guarda ni corrige antes de que getUser confirme", async () => {
    const auth = diferida<unknown>();
    obtenerUsuario = () => auth.promesa;
    const { POST } = await import("./route");
    const respuestaP = POST(entregar("exámenes"));

    await new Promise((r) => setTimeout(r, 0));
    expect(guardados).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();

    auth.resolver({ data: { user: null }, error: { message: "inválida" } });
    const res = await respuestaP;
    expect(res.status).toBe(401);
    expect(guardados).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("con sesión inválida descarta lo leído, responde 401 y captura rechazos adelantados", async () => {
    const aviso = diferida<Response | null>();
    const quiz = diferida<unknown>();
    obtenerUsuario = async () => ({ data: { user: null }, error: { message: "expired" } });
    revisarAviso = () => aviso.promesa;
    leerQuiz = () => quiz.promesa;

    const { POST } = await import("./route");
    const res = await POST(borrador("exámenes"));
    expect(res.status).toBe(401);
    expect(await res.json()).toEqual({ error: "Entra con tu correo de la universidad." });
    expect(guardados).toHaveLength(0);

    // Rechazos posteriores a la respuesta 401 no quedan sin capturar.
    aviso.rechazar(new Error("fallo aviso"));
    quiz.rechazar(new Error("fallo quiz"));
    await new Promise((r) => setTimeout(r, 0));
  });

  it("si getUser falla con error responde 401 y no deja rechazos sin capturar", async () => {
    obtenerUsuario = () => Promise.reject(new Error("auth caída"));
    leerQuiz = () => Promise.reject(new Error("base caída"));

    const { POST } = await import("./route");
    const res = await POST(borrador("exámenes"));
    expect(res.status).toBe(401);
    expect(await res.json()).toEqual({ error: "Entra con tu correo de la universidad." });
    expect(guardados).toHaveLength(0);
  });

  it("con id distinto al de la sesión local descarta lo leído y relee con el id confirmado (quiz ajeno -> 404)", async () => {
    duenoQuiz = "otro";
    obtenerSesion = async () => sesionConSub("otro");
    obtenerUsuario = async () => ({ data: { user: { id: "alumno" } }, error: null });
    const avisos: string[] = [];
    const lecturas: string[] = [];
    revisarAviso = async (userId) => {
      avisos.push(userId);
      return null;
    };
    leerQuiz = async (filtros) => {
      lecturas.push(String(filtros.user_id));
      return filtros.user_id === duenoQuiz ? { data: intento, error: null } : { data: null, error: null };
    };

    const { POST } = await import("./route");
    const res = await POST(borrador("exámenes"));
    expect(res.status).toBe(404);
    expect(await res.json()).toEqual({ error: "No encontré ese quiz." });
    expect(avisos).toEqual(["otro", "alumno"]);
    expect(lecturas).toEqual(["otro", "alumno"]);
    expect(guardados).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("con id distinto relee en orden con el id confirmado y guarda si el quiz es suyo", async () => {
    duenoQuiz = "alumno";
    obtenerSesion = async () => sesionConSub("otro");
    obtenerUsuario = async () => ({ data: { user: { id: "alumno" } }, error: null });
    revisarAviso = async (userId) => (userId === "otro"
      ? Response.json({ error: "aviso" }, { status: 403 })
      : null);
    leerQuiz = (filtros) => (filtros.user_id === "otro"
      ? Promise.reject(new Error("fallo adelanto"))
      : Promise.resolve({ data: intento, error: null }));

    const { POST } = await import("./route");
    const res = await POST(borrador("exámenes"));
    expect(res.status).toBe(200);
    expect(guardados).toHaveLength(1);
    expect(filtrosGuardados).toEqual([{ id: ID, user_id: "alumno", version: 1 }]);
    expect((await res.json()).respuestas).toEqual({ i1: { "0": "exámenes" } });
  });

  it("mantiene el orden de rechazos: 401 antes que 403 y 403 antes que 404, sin guardar", async () => {
    const { POST } = await import("./route");

    // Sesión inválida + aviso 403 + quiz inexistente -> 401
    duenoQuiz = "otro";
    obtenerUsuario = async () => ({ data: { user: null }, error: null });
    revisarAviso = async () => Response.json({ error: "aviso" }, { status: 403 });
    const res401 = await POST(borrador("exámenes"));
    expect(res401.status).toBe(401);

    // Sesión válida + aviso 403 + fallo de lectura del quiz -> 403 (y sin rechazo suelto)
    obtenerUsuario = async () => ({ data: { user: { id: "alumno" } }, error: null });
    leerQuiz = () => Promise.reject(new Error("fallo quiz"));
    const res403 = await POST(borrador("exámenes"));
    expect(res403.status).toBe(403);
    expect(await res403.json()).toEqual({ error: "aviso" });

    // Sesión válida + aviso 403 + quiz ajeno/inexistente -> 403, no 404
    leerQuiz = null;
    const res403SinQuiz = await POST(borrador("exámenes"));
    expect(res403SinQuiz.status).toBe(403);
    expect(await res403SinQuiz.json()).toEqual({ error: "aviso" });

    // Sesión válida + aviso aceptado + quiz ajeno -> 404
    revisarAviso = async () => null;
    const res404 = await POST(borrador("exámenes"));
    expect(res404.status).toBe(404);
    expect(await res404.json()).toEqual({ error: "No encontré ese quiz." });
    expect(guardados).toHaveLength(0);
    expect(pedirJSON).not.toHaveBeenCalled();
  });

  it("sin sesión local consulta en orden (getUser, aviso, quiz) sin adelantar nada", async () => {
    obtenerSesion = async () => ({ data: { session: null }, error: null });
    const orden: string[] = [];
    const auth = diferida<unknown>();
    const aviso = diferida<Response | null>();
    obtenerUsuario = () => {
      orden.push("getUser");
      return auth.promesa;
    };
    revisarAviso = () => {
      orden.push("aviso");
      return aviso.promesa;
    };
    leerQuiz = async () => {
      orden.push("quiz");
      return { data: intento, error: null };
    };

    const { POST } = await import("./route");
    const respuestaP = POST(borrador("exámenes"));

    await new Promise((r) => setTimeout(r, 0));
    expect(orden).toEqual(["getUser"]);

    auth.resolver({ data: { user: { id: "alumno" } }, error: null });
    await new Promise((r) => setTimeout(r, 0));
    expect(orden).toEqual(["getUser", "aviso"]);

    aviso.resolver(null);
    const res = await respuestaP;
    expect(res.status).toBe(200);
    expect(orden).toEqual(["getUser", "aviso", "quiz"]);
  });

  it("en armar no usa sesión local ni adelanta lecturas", async () => {
    const { secciones, tiempos, vistas } = estado(0);
    pedirJSON.mockReset().mockResolvedValue({ ok: true, secciones, tiempos, vistas });
    const { POST } = await import("./route");
    const res = await POST(new Request("http://localhost/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accion: "armar", modo: "temas", temas: ["sustantivo"] }),
    }));
    expect(res.status).toBe(200);
    expect(llamadasSesion).toBe(0);
  });
});
