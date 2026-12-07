import { beforeEach, describe, expect, it, vi } from "vitest";

type Resultado = { data: unknown; error: unknown };

const estado: { user: { id: string } | null; actualizadas: Resultado; perfil: Resultado } = {
  user: { id: "u1" },
  actualizadas: { data: [], error: null },
  perfil: { data: null, error: null },
};
const cambios: Record<string, unknown>[] = [];

function lectura() {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    maybeSingle: async () => estado.perfil,
  };
  return nodo;
}

function actualizacion() {
  const nodo = {
    eq: () => nodo,
    or: () => nodo,
    select: async () => estado.actualizadas,
  };
  return nodo;
}

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: estado.user } }) },
    from: () => ({
      update: (fila: Record<string, unknown>) => {
        cambios.push(fila);
        return actualizacion();
      },
      select: () => lectura(),
    }),
  }),
}));

import { VERSION_AVISO } from "@/lib/perfil";
import { POST } from "./route";

describe("POST /api/consentimiento", () => {
  beforeEach(() => {
    estado.user = { id: "u1" };
    estado.actualizadas = { data: [], error: null };
    estado.perfil = { data: null, error: null };
    cambios.length = 0;
    vi.spyOn(console, "error").mockImplementation(() => undefined);
  });

  it("registra la versión vigente cuando actualiza la fila", async () => {
    estado.actualizadas = { data: [{ user_id: "u1" }], error: null };
    const res = await POST();
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
    expect(cambios[0]).toMatchObject({ consentimiento_version: VERSION_AVISO });
  });

  it("responde ok si el perfil ya tenía la versión vigente", async () => {
    estado.perfil = { data: { consentimiento_en: "2026-12-06T10:00:00Z", consentimiento_version: VERSION_AVISO }, error: null };
    const res = await POST();
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
  });

  it("explica qué hacer si falta el perfil, sin dar éxito", async () => {
    const res = await POST();
    expect(res.status).toBe(409);
    expect((await res.json()).error).toMatch(/perfil/);
  });

  it("no da éxito si no cambió ninguna fila y la versión sigue vieja", async () => {
    estado.perfil = { data: { consentimiento_en: "2026-12-02T10:00:00Z", consentimiento_version: "2026-12-02d" }, error: null };
    const res = await POST();
    expect(res.status).toBe(500);
  });

  it("no da éxito si la base devuelve error", async () => {
    estado.actualizadas = { data: null, error: { code: "42501" } };
    const res = await POST();
    expect(res.status).toBe(500);
  });

  it("pide entrar si no hay sesión", async () => {
    estado.user = null;
    const res = await POST();
    expect(res.status).toBe(401);
    expect(cambios).toHaveLength(0);
  });
});
