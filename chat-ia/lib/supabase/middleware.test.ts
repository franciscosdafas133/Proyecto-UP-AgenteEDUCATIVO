import { NextRequest } from "next/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("@supabase/ssr", () => ({
  createServerClient: (_url: string, _clave: string, opciones: {
    cookies: { setAll: (c: { name: string; value: string; options: object }[], h: Record<string, string>) => void };
  }) => ({
    auth: {
      getUser: async () => {
        opciones.cookies.setAll([{ name: "sb-token", value: "nuevo", options: {} }], {
          "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
          Expires: "0",
          Pragma: "no-cache",
        });
        return { data: { user: { id: "u1", email: "alumno@alum.up.edu.pe" } } };
      },
    },
  }),
}));

describe("updateSession", () => {
  it("copia las cabeceras anti-caché cuando renueva la sesión", async () => {
    const { updateSession } = await import("@/lib/supabase/middleware");
    const respuesta = await updateSession(new NextRequest("https://pluma.test/"));
    expect(respuesta.headers.get("Cache-Control")).toContain("no-store");
    expect(respuesta.headers.get("Pragma")).toBe("no-cache");
    expect(respuesta.cookies.get("sb-token")?.value).toBe("nuevo");
  });
});
