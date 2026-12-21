import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/supabase/server", () => ({
  createClient: vi.fn(),
}));

describe("POST /api/auth/reenviar", () => {
  it("responde 409 mientras la confirmación está apagada", async () => {
    delete process.env.CONFIRMAR_CORREO;
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/auth/reenviar", {
      method: "POST",
      body: JSON.stringify({ email: "alumno@alum.up.edu.pe" }),
    }));
    expect(res.status).toBe(409);
  });

  it("responde 413 a un cuerpo demasiado grande sin llamar a Supabase", async () => {
    process.env.CONFIRMAR_CORREO = "1";
    const { createClient } = await import("@/lib/supabase/server");
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/auth/reenviar", {
      method: "POST",
      body: JSON.stringify({ email: "alumno@alum.up.edu.pe", relleno: "a".repeat(5000) }),
    }));
    expect(res.status).toBe(413);
    expect(createClient).not.toHaveBeenCalled();
    delete process.env.CONFIRMAR_CORREO;
  });
});
