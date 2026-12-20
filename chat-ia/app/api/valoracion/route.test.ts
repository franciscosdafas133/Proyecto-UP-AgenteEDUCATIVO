import { beforeEach, describe, expect, it, vi } from "vitest";

const estado: {
  user: { id: string } | null;
  rpcError: { code: string; message?: string } | null;
} = {
  user: { id: "u1" },
  rpcError: null,
};

const llamadasRpc: { fn: string; params: Record<string, unknown> }[] = [];

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: estado.user } }) },
    rpc: async (fn: string, params: Record<string, unknown>) => {
      llamadasRpc.push({ fn, params });
      return { data: null, error: estado.rpcError };
    },
  }),
}));

import { POST } from "./route";

const TURNO_OK = "11111111-1111-4111-8111-111111111111";

function pedido(cuerpo: unknown) {
  return new Request("http://localhost/api/valoracion", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: typeof cuerpo === "string" ? cuerpo : JSON.stringify(cuerpo),
  });
}

describe("POST /api/valoracion", () => {
  beforeEach(() => {
    estado.user = { id: "u1" };
    estado.rpcError = null;
    llamadasRpc.length = 0;
    vi.spyOn(console, "error").mockImplementation(() => undefined);
  });

  it("rechaza con 413 un cuerpo demasiado grande", async () => {
    const res = await POST(pedido({ turnoId: TURNO_OK, valor: 1, relleno: "a".repeat(5000) }));
    expect(res.status).toBe(413);
    expect(llamadasRpc).toHaveLength(0);
  });

  it("rechaza JSON inválido con 400", async () => {
    const res = await POST(pedido("{mal-json"));
    expect(res.status).toBe(400);
    expect(llamadasRpc).toHaveLength(0);
  });

  it("rechaza turnoId inválido o ausente con 400", async () => {
    for (const turnoId of [undefined, null, 123, "", "no-es-uuid", "11111111-1111-9111-8111-111111111111"]) {
      const res = await POST(pedido({ turnoId, valor: 1 }));
      expect(res.status).toBe(400);
    }
    expect(llamadasRpc).toHaveLength(0);
  });

  it("rechaza valor distinto de 1, -1 o null con 400", async () => {
    for (const valor of [0, 2, -2, "1", true, undefined]) {
      const res = await POST(pedido({ turnoId: TURNO_OK, valor }));
      expect(res.status).toBe(400);
    }
    expect(llamadasRpc).toHaveLength(0);
  });

  it("sin sesión responde 401 y no llama a la base", async () => {
    estado.user = null;
    const res = await POST(pedido({ turnoId: TURNO_OK, valor: 1 }));
    expect(res.status).toBe(401);
    expect(llamadasRpc).toHaveLength(0);
  });

  it.each([1, -1, null] as const)("guarda valoración válida (%s) llamando a valorar_respuesta", async (valor) => {
    const res = await POST(pedido({ turnoId: TURNO_OK, valor }));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
    expect(llamadasRpc).toEqual([
      { fn: "valorar_respuesta", params: { p_turno: TURNO_OK, p_valor: valor } },
    ]);
  });

  it("si la función RPC devuelve error responde 400", async () => {
    estado.rpcError = { code: "P0001", message: "turno ajeno" };
    const res = await POST(pedido({ turnoId: TURNO_OK, valor: -1 }));
    expect(res.status).toBe(400);
    expect(llamadasRpc).toHaveLength(1);
  });
});
