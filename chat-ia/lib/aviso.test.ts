import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/supabase/server", () => ({ createClient: vi.fn() }));

import { avisoVigente, exigirAviso } from "@/lib/aviso";
import { VERSION_AVISO } from "@/lib/perfil";

function cliente(resultado: { data: unknown; error: unknown }) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    maybeSingle: async () => resultado,
  };
  return { from: vi.fn(() => nodo) } as unknown as Parameters<typeof exigirAviso>[0];
}

const vigente = { rol: "alumno", consentimiento_en: "2026-12-06T10:00:00Z", consentimiento_version: VERSION_AVISO };

describe("avisoVigente", () => {
  it("exige fecha y versión vigente al alumno", () => {
    expect(avisoVigente(vigente)).toBe(true);
    expect(avisoVigente({ ...vigente, consentimiento_version: "2026-12-02d" })).toBe(false);
    expect(avisoVigente({ ...vigente, consentimiento_en: null })).toBe(false);
    expect(avisoVigente({ rol: "alumno", consentimiento_en: null, consentimiento_version: null })).toBe(false);
    expect(avisoVigente(null)).toBe(false);
  });

  it("no pide el aviso al docente", () => {
    expect(avisoVigente({ rol: "docente", consentimiento_en: null, consentimiento_version: null })).toBe(true);
  });
});

describe("exigirAviso", () => {
  it("rechaza con 403 a quien no aceptó el aviso", async () => {
    const res = await exigirAviso(cliente({ data: { rol: "alumno", consentimiento_en: null, consentimiento_version: null }, error: null }), "u1");
    expect(res?.status).toBe(403);
    expect(await res?.json()).toEqual({ error: "aviso" });
  });

  it("rechaza con 403 una aceptación de una versión anterior", async () => {
    const res = await exigirAviso(cliente({ data: { ...vigente, consentimiento_version: "2026-12-02d" }, error: null }), "u1");
    expect(res?.status).toBe(403);
    expect(await res?.json()).toEqual({ error: "aviso" });
  });

  it("rechaza con 403 si falta el perfil", async () => {
    const res = await exigirAviso(cliente({ data: null, error: null }), "u1");
    expect(res?.status).toBe(403);
  });

  it("deja pasar la aceptación vigente", async () => {
    expect(await exigirAviso(cliente({ data: vigente, error: null }), "u1")).toBeNull();
  });

  it("deja pasar al docente", async () => {
    expect(await exigirAviso(cliente({ data: { rol: "docente", consentimiento_en: null, consentimiento_version: null }, error: null }), "u1")).toBeNull();
  });

  it("no deja pasar si no pudo leer el perfil", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const res = await exigirAviso(cliente({ data: null, error: { code: "500" } }), "u1");
    expect(res?.status).toBe(503);
  });
});
