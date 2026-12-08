import { beforeEach, describe, expect, it, vi } from "vitest";

type Resultado = { data: unknown; error: unknown };

const estado: { user: { id: string } | null; sesiones: Resultado; turnos: Resultado } = {
  user: { id: "u1" },
  sesiones: { data: [], error: null },
  turnos: { data: [], error: null },
};
const filtros: { tabla: string; metodo: string; args: unknown[] }[] = [];

function consulta(tabla: "sesiones" | "turnos") {
  const nodo: Record<string, unknown> = {};
  for (const metodo of ["select", "eq", "in", "order"]) {
    nodo[metodo] = (...args: unknown[]) => {
      filtros.push({ tabla, metodo, args });
      return nodo;
    };
  }
  nodo.limit = async () => estado[tabla];
  return nodo;
}

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: estado.user } }) },
    from: (tabla: "sesiones" | "turnos") => consulta(tabla),
  }),
}));

const S1 = "11111111-1111-4111-8111-111111111111";

describe("GET /api/historial", () => {
  beforeEach(() => {
    estado.user = { id: "u1" };
    estado.sesiones = { data: [], error: null };
    estado.turnos = { data: [], error: null };
    filtros.length = 0;
  });

  it("sin sesión iniciada responde 401", async () => {
    estado.user = null;
    const { GET } = await import("./route");
    expect((await GET()).status).toBe(401);
  });

  it("solo pide las sesiones del propio alumno y arma sus conversaciones", async () => {
    estado.sesiones = { data: [{ id: S1, inicio: "2026-12-07T05:00:00Z" }], error: null };
    estado.turnos = {
      data: [
        { id: "p1", sesion_id: S1, rol: "user", texto_anonimizado: "hola", creado: "2026-12-07T05:00:01Z", pregunta_id: null, valoracion: null },
        { id: "r1", sesion_id: S1, rol: "assistant", texto_anonimizado: "respuesta", creado: "2026-12-07T05:00:02Z", pregunta_id: "p1", valoracion: null },
      ],
      error: null,
    };
    const { GET } = await import("./route");
    const res = await GET();
    expect(res.status).toBe(200);
    expect(res.headers.get("cache-control")).toBe("no-store");
    const cuerpo = await res.json();
    expect(cuerpo.conversaciones).toHaveLength(1);
    expect(cuerpo.conversaciones[0].messages.map((m: { content: string }) => m.content)).toEqual(["hola", "respuesta"]);
    expect(filtros).toContainEqual({ tabla: "sesiones", metodo: "eq", args: ["user_id", "u1"] });
    expect(filtros).toContainEqual({ tabla: "turnos", metodo: "in", args: ["sesion_id", [S1]] });
  });

  it("sin sesiones no consulta los turnos", async () => {
    const { GET } = await import("./route");
    const cuerpo = await (await GET()).json();
    expect(cuerpo.conversaciones).toEqual([]);
    expect(filtros.some((f) => f.tabla === "turnos")).toBe(false);
  });

  it("si falla la base responde 502", async () => {
    estado.sesiones = { data: null, error: { code: "XX000" } };
    const { GET } = await import("./route");
    expect((await GET()).status).toBe(502);
  });
});
