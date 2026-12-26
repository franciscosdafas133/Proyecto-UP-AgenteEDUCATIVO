import { beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";
import { GALLETA_FECHA } from "@/lib/probador";

const ejecutarPython = vi.fn();
const abrirFlujo = vi.fn();
let servidor = false;
let esDemo = false;
let galletas: Record<string, string> = {};

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (n: string) => (n in galletas ? { name: n, value: galletas[n] } : undefined) }),
}));
vi.mock("@/lib/pluma-proceso", async () => ({
  cupoChat: (await import("@/lib/pruebas/cupo")).cupoFalso(),
  ejecutarPython: (...args: unknown[]) => ejecutarPython(...args),
  mensajeAlumno: () => "Error",
}));
vi.mock("@/lib/pluma-servicio", () => ({
  usarServidor: () => servidor,
  abrirFlujo: (...args: unknown[]) => abrirFlujo(...args),
}));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => null }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "u1" } } }) },
    from: (tabla: string) => {
      const fila = tabla === "perfiles"
        ? { rol: "alumno", es_demo: esDemo, consentimiento_en: "2026-12-06T00:00:00Z", consentimiento_version: VERSION_AVISO }
        : tabla === "cursos" ? { id: "curso" }
        : tabla === "sesiones" ? { id: "sesion" }
        : null;
      const nodo = {
        select: () => nodo, eq: () => nodo, order: () => nodo, limit: () => nodo,
        maybeSingle: async () => ({ data: fila, error: null }),
        insert: () => Promise.resolve({ data: null, error: null }),
        then: (ok: (v: unknown) => unknown, mal?: (e: unknown) => unknown) => Promise.resolve({ data: [], error: null }).then(ok, mal),
      };
      return nodo;
    },
    rpc: async (nombre: string) => ({ data: nombre === "reservar_uso" ? true : null, error: null }),
  }),
}));

import { POST } from "./route";

async function enviar(extra: Record<string, unknown> = {}) {
  const res = await POST(new Request("https://pluma.local/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages: [{ role: "user", content: "Hola" }], ...extra }),
  }));
  expect(res.status).toBe(200);
  await res.text();
  const crudo = servidor ? abrirFlujo.mock.calls.at(-1)?.[0] : ejecutarPython.mock.calls.at(-1)?.[1];
  return JSON.parse(String(crudo));
}

beforeEach(() => {
  servidor = false;
  esDemo = false;
  galletas = {};
  ejecutarPython.mockReset().mockResolvedValue({ code: 0, stdout: JSON.stringify({ texto: "ok" }), stderr: "" });
  abrirFlujo.mockReset().mockImplementation(async () => ({
    cuerpo: new ReadableStream({ start(c) { c.enqueue(new TextEncoder().encode("ok")); c.close(); } }),
    fin: Promise.resolve({ tipo: "fin", estado: "ok", texto: "ok" }),
  }));
});

describe("POST /api/chat · fecha de prueba", () => {
  it.each([false, true])("en una cuenta de demostración envía cuenta_prueba y la fecha de la cookie (servidor=%s)", async (conServidor) => {
    servidor = conServidor;
    esDemo = true;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const enviado = await enviar({ cuenta_prueba: false, fecha_prueba: "2027-02-18" });
    expect(enviado.cuenta_prueba).toBe(true);
    expect(enviado.fecha_prueba).toBe("2027-01-12");
  });

  it("en una cuenta de demostración sin cookie o con fecha inválida envía cuenta_prueba sin fecha_prueba", async () => {
    esDemo = true;
    let enviado = await enviar();
    expect(enviado.cuenta_prueba).toBe(true);
    expect(enviado).not.toHaveProperty("fecha_prueba");

    galletas[GALLETA_FECHA] = "2027-03-01";
    enviado = await enviar({ fecha_prueba: "2027-01-12" });
    expect(enviado.cuenta_prueba).toBe(true);
    expect(enviado).not.toHaveProperty("fecha_prueba");
  });

  it("en una cuenta real ignora la cookie y descarta cuenta_prueba y fecha_prueba del cuerpo", async () => {
    esDemo = false;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const enviado = await enviar({ cuenta_prueba: true, fecha_prueba: "2027-01-12" });
    expect(enviado.cuenta_prueba).toBe(false);
    expect(enviado).not.toHaveProperty("fecha_prueba");
  });
});
