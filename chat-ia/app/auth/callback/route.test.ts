import { beforeEach, describe, expect, it, vi } from "vitest";

const createClient = vi.fn();

vi.mock("@/lib/supabase/server", () => ({
  createClient: () => createClient(),
}));

function cliente(opciones: {
  error?: boolean;
  email?: string | null;
  rol?: string | null;
}) {
  const signOut = vi.fn().mockResolvedValue({ error: null });
  return {
    auth: {
      exchangeCodeForSession: vi.fn().mockResolvedValue({ error: opciones.error ? { message: "fallo" } : null }),
      getUser: vi.fn().mockResolvedValue({
        data: { user: opciones.email === undefined ? { id: "u1", email: "ana@alum.up.edu.pe" } : opciones.email ? { id: "u1", email: opciones.email } : null },
      }),
      signOut,
    },
    from: () => ({
      select: () => ({
        eq: () => ({
          maybeSingle: async () => ({ data: opciones.rol === null ? null : { rol: opciones.rol ?? "alumno" } }),
        }),
      }),
    }),
  };
}

describe("GET /auth/callback", () => {
  beforeEach(() => {
    createClient.mockReset();
  });

  it("manda al login si Google vuelve con error o sin código", async () => {
    const { GET } = await import("./route");
    expect((await GET(new Request("https://pluma.local/auth/callback?error=access_denied"))).headers.get("location"))
      .toBe("/login?error=acceso");
    expect((await GET(new Request("https://pluma.local/auth/callback"))).headers.get("location"))
      .toBe("/login?error=codigo");
    expect(createClient).not.toHaveBeenCalled();
  });

  it("cierra la sesión si el correo no es de la universidad", async () => {
    const supabase = cliente({ email: "persona@gmail.com" });
    createClient.mockResolvedValue(supabase);
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/login?error=dominio");
    expect(supabase.auth.signOut).toHaveBeenCalledOnce();
  });

  it("sigue mandando al login de dominio si no se puede cerrar la sesión ajena", async () => {
    const supabase = cliente({ email: "persona@gmail.com" });
    supabase.auth.signOut.mockResolvedValue({ error: { message: "fallo" } });
    createClient.mockResolvedValue(supabase);
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/login?error=dominio");
  });

  it("deja entrar al alumno con correo institucional", async () => {
    createClient.mockResolvedValue(cliente({ email: "ana@alum.up.edu.pe", rol: "alumno" }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/");
  });

  it("acepta el correo institucional aunque venga en mayúsculas", async () => {
    createClient.mockResolvedValue(cliente({ email: "Ana@ALUM.UP.EDU.PE", rol: "alumno" }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/");
  });

  it("lleva al docente a su sala", async () => {
    createClient.mockResolvedValue(cliente({ email: "profe@up.edu.pe", rol: "docente" }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/docente");
  });

  it("trata el rechazo del alta como dominio ajeno", async () => {
    const { GET } = await import("./route");
    const res = await GET(new Request(
      "https://pluma.local/auth/callback?error=server_error&error_description=Database%20error%20saving%20new%20user",
    ));
    expect(res.headers.get("location")).toBe("/login?error=dominio");
    expect(createClient).not.toHaveBeenCalled();
  });

  it("manda al login si falla el canje del código", async () => {
    createClient.mockResolvedValue(cliente({ error: true }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/login?error=acceso");
  });

  it("manda al login si el canje no deja usuario", async () => {
    const supabase = cliente({ email: null });
    createClient.mockResolvedValue(supabase);
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/login?error=acceso");
  });

  it("respeta un next interno del alumno y lo ignora si no es seguro", async () => {
    createClient.mockResolvedValue(cliente({ email: "ana@alum.up.edu.pe", rol: "alumno" }));
    const { GET } = await import("./route");
    expect((await GET(new Request("https://pluma.local/auth/callback?code=abc&next=/quiz"))).headers.get("location"))
      .toBe("/quiz");
    expect((await GET(new Request("https://pluma.local/auth/callback?code=abc&next=https://malo.com"))).headers.get("location"))
      .toBe("/");
  });

  it("lleva al alumno a inicio si todavía no hay perfil", async () => {
    createClient.mockResolvedValue(cliente({ email: "ana@alum.up.edu.pe", rol: null }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/");
  });
});
