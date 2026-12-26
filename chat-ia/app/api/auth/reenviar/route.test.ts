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

  it("con la confirmación activa pide el correo a Supabase una vez", async () => {
    process.env.CONFIRMAR_CORREO = "1";
    const resend = vi.fn(async () => ({ error: null }));
    const { createClient } = await import("@/lib/supabase/server");
    vi.mocked(createClient).mockResolvedValueOnce({ auth: { resend } } as never);
    const { POST } = await import("./route");
    const res = await POST(new Request("https://pluma.local/api/auth/reenviar", {
      method: "POST",
      body: JSON.stringify({ email: " Alumno@alum.up.edu.pe " }),
    }));
    expect(res.status).toBe(204);
    expect(resend).toHaveBeenCalledExactlyOnceWith({ type: "signup", email: "alumno@alum.up.edu.pe" });
    vi.mocked(createClient).mockClear();
    delete process.env.CONFIRMAR_CORREO;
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
