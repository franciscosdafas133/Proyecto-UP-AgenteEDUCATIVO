import { beforeEach, describe, expect, it, vi } from "vitest";
import { olvidarPausasBanco } from "@/lib/practica";

const pedirJSON = vi.fn();

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));
vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => null }));

function consulta(resultado: unknown) {
  const nodo = {
    select: () => nodo, eq: () => nodo, order: () => nodo, limit: () => nodo,
    maybeSingle: async () => resultado,
    single: async () => resultado,
    then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) =>
      Promise.resolve({ data: null, count: 0, error: null }).then(ok, mal),
  };
  return nodo;
}

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) },
    from: () => consulta({ data: { id: "curso", rol: "alumno", es_demo: false }, error: null }),
    rpc: async () => ({ data: true, error: null }),
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: () => ({
      ...consulta({ data: null, error: null }),
      upsert: () => consulta({ data: { id: "banco" }, error: null }),
      insert: () => consulta({ data: { id: "p1", version: 1 }, error: null }),
    }),
  }),
}));

import { POST } from "./route";

beforeEach(() => {
  olvidarPausasBanco();
  pedirJSON.mockReset().mockResolvedValue({
    ok: true,
    banco: { casos: [] },
    huella: "h",
    estado: {},
    vista: { fase: "principal", tema: "Coma", caso: 1, total: 1, mensajes: [], ideas: [], acciones: ["responder"] },
  });
});

it("descarta cuenta_prueba y fecha_prueba si los manda el navegador", async () => {
  const res = await POST(new Request("http://localhost/api/practica", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ accion: "iniciar", temaId: "coma", cuenta_prueba: true, fecha_prueba: "2027-01-12" }),
  }));
  expect(res.status).toBe(200);
  const enviado = pedirJSON.mock.calls[0][1] as Record<string, unknown>;
  expect(enviado).not.toHaveProperty("cuenta_prueba");
  expect(enviado).not.toHaveProperty("fecha_prueba");
});
