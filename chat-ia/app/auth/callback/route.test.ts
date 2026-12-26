import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import { GALLETA_BOTON, GALLETA_FRANJA, GALLETA_PROPIA } from "@/lib/probador";

const createClient = vi.fn();
let galletas: Record<string, string> = {};

vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (nombre: string) => nombre in galletas ? { name: nombre, value: galletas[nombre] } : undefined,
    set: (nombre: string, valor: string, opciones: object) => {
      expect(opciones).toMatchObject({ httpOnly: true, sameSite: "lax" });
      galletas[nombre] = valor;
    },
    delete: (nombre: string) => { delete galletas[nombre]; },
  }),
}));

vi.mock("@/lib/supabase/server", () => ({
  createClient: () => createClient(),
}));

function cliente(opciones: {
  error?: boolean;
  email?: string | null;
  rol?: string | null;
  acceso?: string | null | { code: string };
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
    rpc: vi.fn(async () => typeof opciones.acceso === "object" && opciones.acceso
      ? { data: null, error: opciones.acceso } : { data: opciones.acceso ?? null, error: null }),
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
    galletas = {};
  });
  afterEach(() => { vi.useRealTimers(); });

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

  it("distingue el alta fallida de una cuenta ajena", async () => {
    const { GET } = await import("./route");
    const res = await GET(new Request(
      "https://pluma.local/auth/callback?error=server_error&error_description=Database%20error%20saving%20new%20user",
    ));
    expect(res.headers.get("location")).toBe("/login?error=alta");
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

  it.each([
    ["alumno", "/prueba", "/prueba"],
    ["alumno", "/quiz?id=7", "/quiz?id=7"],
    ["alumno", "https://malo.com/x", "/"],
    ["alumno", "//malo.com", "/"],
    ["docente", "/prueba", "/prueba"],
    ["docente", "/docente?seccion=b", "/docente?seccion=b"],
    ["docente", "/", "/docente"],
    ["docente", "//malo.com", "/docente"],
    ["docente", "/desarrollador?pestana=encuesta", "/desarrollador?pestana=encuesta"],
    ["alumno", "/desarrollador", "/desarrollador"],
    ["docente", "/pruebas?alumno=2", "/pruebas?alumno=2"],
  ])("a un %s que pidió %s antes de entrar lo lleva a %s", async (rol, pedido, destino) => {
    galletas = { [GALLETA_DESTINO]: pedido };
    createClient.mockResolvedValue(cliente({ rol }));
    const { GET } = await import("./route");
    expect((await GET(new Request("https://pluma.local/auth/callback?code=abc"))).headers.get("location")).toBe(destino);
  });

  it.each([
    ["un probador", "alumno", "probador", "/", true],
    ["la profesora que prueba", "docente", "probador", "/docente", true],
    ["un desarrollador", "alumno", "desarrollador", "/desarrollador", true],
    ["un desarrollador que es docente", "docente", "desarrollador", "/desarrollador", true],
    ["un alumno", "alumno", null, "/", false],
    ["una docente que no prueba", "docente", null, "/docente", false],
    ["quien no se pudo comprobar", "docente", { code: "PGRST202" }, "/docente", false],
  ])("al entrar con Google lleva a %s a su lugar, con el botón solo si puede probar", async (_quien, rol, acceso, destino, boton) => {
    // La marca de quien entró antes en este navegador no pasa a la persona nueva.
    galletas = boton ? {} : { [GALLETA_BOTON]: "1" };
    createClient.mockResolvedValue(cliente({ rol, acceso }));
    const { GET } = await import("./route");
    expect((await GET(new Request("https://pluma.local/auth/callback?code=abc"))).headers.get("location")).toBe(destino);
    expect(GALLETA_BOTON in galletas).toBe(boton);
  });

  it("un probador que pidió otra página va a esa", async () => {
    galletas = { [GALLETA_DESTINO]: "/quiz" };
    createClient.mockResolvedValue(cliente({ rol: "alumno", acceso: "probador" }));
    const { GET } = await import("./route");
    expect((await GET(new Request("https://pluma.local/auth/callback?code=abc"))).headers.get("location")).toBe("/quiz");
    expect(GALLETA_BOTON in galletas).toBe(true);
  });

  it("si la base no contesta el permiso, la persona entra igual a los 2 s y sin el botón", async () => {
    vi.useFakeTimers();
    galletas = { [GALLETA_BOTON]: "1" };
    const supabase = cliente({ rol: "docente" });
    supabase.rpc.mockReturnValue(new Promise(() => {}));
    // El perfil también tarda: si se pidieran uno tras otro, a los 2 s no habría terminado.
    supabase.from = () => ({ select: () => ({ eq: () => ({ maybeSingle: () => new Promise((listo) => setTimeout(() => listo({ data: { rol: "docente" } }), 1900)) }) }) });
    createClient.mockResolvedValue(supabase);
    const { GET } = await import("./route");
    let respuesta: Response | undefined;
    void GET(new Request("https://pluma.local/auth/callback?code=abc")).then((r) => { respuesta = r; });
    await vi.advanceTimersByTimeAsync(2000);
    expect(respuesta?.headers.get("location")).toBe("/docente");
    expect(galletas).not.toHaveProperty(GALLETA_BOTON);
  });

  it("borra la sesión que quedó guardada al probar", async () => {
    galletas = { [GALLETA_PROPIA]: "x", [GALLETA_FRANJA]: "Ana" };
    createClient.mockResolvedValue(cliente({}));
    const { GET } = await import("./route");
    await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(galletas).toEqual({});
  });

  it("lleva al alumno a inicio si todavía no hay perfil", async () => {
    createClient.mockResolvedValue(cliente({ email: "ana@alum.up.edu.pe", rol: null }));
    const { GET } = await import("./route");
    const res = await GET(new Request("https://pluma.local/auth/callback?code=abc"));
    expect(res.headers.get("location")).toBe("/");
  });
});
