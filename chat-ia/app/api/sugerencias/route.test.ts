import { beforeEach, describe, expect, it, vi } from "vitest";
import { MAX_SUGERENCIA } from "@/lib/sugerencias";

const UUID_TURNO = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f01";
const UUID_SESION = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f02";
const UUID_QUIZ = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f03";
const UUID_PRACTICA = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f04";
const UUID_SOL = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f05";

let usuario: { id: string } | null = { id: "alumno-1" };
let sinAviso: Response | null = null;
let cupoOk = true;
let errorInsert: { code: string } | null = null;
let filas: Record<string, unknown> = {};
const reservas: unknown[] = [];
const guardadas: unknown[] = [];

vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => sinAviso }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: usuario } }) },
    rpc: async (nombre: string, args: unknown) => {
      reservas.push([nombre, args]);
      return { data: cupoOk, error: null };
    },
  }),
}));

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: (tabla: string) => {
      const filtros: Record<string, unknown> = {};
      const nodo = {
        select: () => nodo,
        eq: (col: string, val: unknown) => {
          filtros[col] = val;
          return nodo;
        },
        maybeSingle: async () => {
          const fuente = filas[tabla];
          if (typeof fuente === "function") return { data: fuente(filtros), error: null };
          return { data: fuente ?? null, error: null };
        },
        insert: async (fila: unknown) => {
          if (errorInsert) return { error: errorInsert };
          guardadas.push(fila);
          return { error: null };
        },
      };
      return nodo;
    },
  }),
}));

function pedir(cuerpo: unknown) {
  return new Request("http://localhost/api/sugerencias", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: typeof cuerpo === "string" ? cuerpo : JSON.stringify(cuerpo),
  });
}

describe("POST /api/sugerencias", () => {
  beforeEach(() => {
    usuario = { id: "alumno-1" };
    sinAviso = null;
    cupoOk = true;
    errorInsert = null;
    reservas.length = 0;
    guardadas.length = 0;
    filas = {
      perfiles: { rol: "alumno", es_demo: false },
      turnos: (f: Record<string, unknown>) => (f.id === UUID_TURNO ? { sesion_id: UUID_SESION } : null),
      sesiones: (f: Record<string, unknown>) => (f.id === UUID_SESION && f.user_id === "alumno-1" ? { id: UUID_SESION } : null),
      quiz_intentos: (f: Record<string, unknown>) => (f.id === UUID_QUIZ && f.user_id === "alumno-1"
        ? { id: UUID_QUIZ, estado: { vistas: [{ id: "coma-01" }] } }
        : null),
      practicas: (f: Record<string, unknown>) => (f.id === UUID_PRACTICA && f.user_id === "alumno-1" ? { id: UUID_PRACTICA } : null),
    };
  });

  it("guarda la sugerencia anonimizada con user_id de la sesión (nunca del cliente) y reserva cupo", async () => {
    const { POST } = await import("./route");
    const res = await POST(pedir({
      pantalla: "chat",
      texto: "Hola, soy Ana, escríbeme a ana@alum.up.edu.pe",
      turnoId: UUID_TURNO,
      solicitudId: UUID_SOL,
      user_id: "impostor",
      userId: "impostor",
    }));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
    expect(reservas).toEqual([["reservar_uso_ruta", { p_ruta: "sugerencia" }]]);
    expect(guardadas).toEqual([expect.objectContaining({
      user_id: "alumno-1",
      pantalla: "chat",
      texto: "Hola, soy [nombre], escríbeme a [correo]",
      turno_id: UUID_TURNO,
      solicitud_clave: expect.stringMatching(/^[0-9a-f]{64}$/),
      de_demo: false,
    })]);
  });

  it("acepta una sugerencia de pregunta de quiz propia y rechaza pregunta ajena o tema desconocido", async () => {
    const { POST } = await import("./route");
    const ok = await POST(pedir({
      pantalla: "quiz",
      texto: "La clave no coincide",
      quizId: UUID_QUIZ,
      preguntaId: "coma-01",
      tema: "coma",
    }));
    expect(ok.status).toBe(200);
    expect(guardadas).toHaveLength(1);

    const mala = await POST(pedir({
      pantalla: "quiz",
      texto: "Otra pregunta",
      quizId: UUID_QUIZ,
      preguntaId: "inexistente",
    }));
    expect(mala.status).toBe(400);

    const malTema = await POST(pedir({
      pantalla: "practica",
      texto: "Tema inventado",
      tema: "no-existe",
    }));
    expect(malTema.status).toBe(400);
    expect(guardadas).toHaveLength(1);
  });

  it("responde igual (403 sinReferencia) si la referencia es de otra persona o no existe, y permite enviar sin referencia", async () => {
    const UUID_INEXISTENTE = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f99";
    const { POST } = await import("./route");

    const casos: Array<[Record<string, unknown>, Record<string, unknown>]> = [
      [{ pantalla: "chat", texto: "Ajeno", turnoId: UUID_TURNO }, { pantalla: "chat", texto: "No existe", turnoId: UUID_INEXISTENTE }],
      [{ pantalla: "quiz", texto: "Ajeno", quizId: UUID_QUIZ, preguntaId: "coma-01" }, { pantalla: "quiz", texto: "No existe", quizId: UUID_INEXISTENTE, preguntaId: "coma-01" }],
      [{ pantalla: "practica", texto: "Ajeno", practicaId: UUID_PRACTICA }, { pantalla: "practica", texto: "No existe", practicaId: UUID_INEXISTENTE }],
    ];

    for (const [ajeno, inexistente] of casos) {
      usuario = { id: "otro-alumno" };
      const resAjeno = await POST(pedir(ajeno));
      const cuerpoAjeno = await resAjeno.json();

      usuario = { id: "alumno-1" };
      const resInexistente = await POST(pedir(inexistente));
      const cuerpoInexistente = await resInexistente.json();

      expect(resAjeno.status).toBe(403);
      expect(resInexistente.status).toBe(403);
      expect(cuerpoAjeno).toEqual(cuerpoInexistente);
      expect(cuerpoAjeno).toMatchObject({ sinReferencia: true });
    }
    expect(guardadas).toHaveLength(0);

    // Reenvío sin la referencia: se guarda normalmente.
    const sinRef = await POST(pedir({ pantalla: "chat", texto: "Sin referencia" }));
    expect(sinRef.status).toBe(200);
    expect(guardadas).toHaveLength(1);
    expect(guardadas[0]).toMatchObject({ user_id: "alumno-1", turno_id: null, quiz_id: null, practica_id: null });
  });

  it("rechaza sin sesión (401), sin aviso (403), cuerpo enorme (413) y texto vacío o >1000 (400)", async () => {
    const { POST } = await import("./route");

    expect((await POST(pedir({ pantalla: "chat", texto: "   " }))).status).toBe(400);
    expect((await POST(pedir({ pantalla: "chat", texto: "a".repeat(MAX_SUGERENCIA + 1) }))).status).toBe(400);
    expect((await POST(pedir(JSON.stringify({ pantalla: "chat", texto: "a".repeat(10_000) })))).status).toBe(413);

    usuario = null;
    expect((await POST(pedir({ pantalla: "repaso", texto: "Buena idea" }))).status).toBe(401);

    usuario = { id: "alumno-1" };
    sinAviso = Response.json({ error: "aviso" }, { status: 403 });
    expect((await POST(pedir({ pantalla: "repaso", texto: "Buena idea" }))).status).toBe(403);
    expect(guardadas).toHaveLength(0);
  });

  it("responde 429 cuando el alumno agotó su cupo de 10 por hora", async () => {
    cupoOk = false;
    const { POST } = await import("./route");
    const res = await POST(pedir({ pantalla: "repaso", texto: "Sugerencia 11" }));
    expect(res.status).toBe(429);
    expect((await res.json()).error).toMatch(/máximo de sugerencias/);
    expect(guardadas).toHaveLength(0);
  });

  it("trata una solicitudId repetida (23505) como guardada sin duplicar", async () => {
    errorInsert = { code: "23505" };
    const { POST } = await import("./route");
    const res = await POST(pedir({ pantalla: "chat", texto: "Dos toques", solicitudId: UUID_SOL }));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
  });
});
