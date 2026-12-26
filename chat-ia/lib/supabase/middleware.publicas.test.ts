import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import { updateSession } from "@/lib/supabase/middleware";

let usuario: { id: string; email: string } | null = null;
const signOut = vi.fn(async () => ({ error: null }));

vi.mock("@supabase/ssr", () => ({
  createServerClient: () => ({
    auth: { getUser: async () => ({ data: { user: usuario } }), signOut },
    rpc: () => ({ abortSignal: async () => ({ error: null }) }),
  }),
}));

async function destino(ruta: string) {
  return (await updateSession(new NextRequest(`https://pluma.test${ruta}`))).headers.get("location");
}

describe("volver a donde ibas", () => {
  const pedir = (ruta: string, cabeceras: Record<string, string>) =>
    updateSession(new NextRequest(`https://pluma.test${ruta}`, { headers: cabeceras }));
  const PAGINA = { accept: "text/html,application/xhtml+xml" };

  it("al pedir entrar, guarda la página en una galleta corta, y la dirección de /login queda limpia", async () => {
    usuario = null;
    const respuesta = await pedir("/prueba?a=1&b=dos%20tres", PAGINA);
    expect(respuesta.headers.get("location")).toBe("https://pluma.test/login");
    expect(respuesta.cookies.get(GALLETA_DESTINO)).toMatchObject({
      value: "/prueba?a=1&b=dos%20tres", httpOnly: true, sameSite: "lax", maxAge: 900, path: "/",
    });
  });

  it.each([
    ["una ruta de datos", "/api/historial", PAGINA],
    ["una precarga", "/", { accept: "*/*" }],
    ["una página pública", "/privacidad", PAGINA],
    ["la pantalla de quien no está en la lista", "/sin-acceso", PAGINA],
  ])("%s no cambia el destino", async (_caso, ruta, cabeceras) => {
    usuario = null;
    expect((await pedir(ruta, cabeceras)).cookies.has(GALLETA_DESTINO)).toBe(false);
  });

  it("la borra al abrir una página ya con sesión, y no antes de que la lea el regreso de Google", async () => {
    usuario = { id: "u1", email: "alumno@alum.up.edu.pe" };
    const con = { ...PAGINA, cookie: `${GALLETA_DESTINO}=%2Fprueba` };
    expect((await pedir("/auth/callback?code=abc", con)).cookies.has(GALLETA_DESTINO)).toBe(false);
    expect((await pedir("/prueba", con)).cookies.get(GALLETA_DESTINO)).toMatchObject({ value: "", expires: new Date(0) });
    expect((await pedir("/prueba", PAGINA)).cookies.has(GALLETA_DESTINO)).toBe(false);
  });
});

describe("rutas públicas", () => {
  beforeEach(() => {
    usuario = null;
    signOut.mockClear();
  });

  it.each(["/login", "/login/demo", "/privacidad", "/auth/callback", "/api/auth/reenviar"])("%s se abre sin sesión", async (ruta) => {
    expect(await destino(ruta)).toBeNull();
  });

  it.each([
    "/", "/repaso", "/quiz", "/foto", "/docente", "/api/chat", "/api/consentimiento", "/api/auth", "/api/auth/reenviar/otra",
    "/login/otra", "/login/demo/otra", "/loginx", "/privacidad/otra", "/privacidadx",
  ])("%s pide entrar", async (ruta) => {
    expect(await destino(ruta)).toBe("https://pluma.test/login");
  });

  it("con una sesión ajena, la política se puede leer y la sesión se cierra", async () => {
    usuario = { id: "u1", email: "persona@gmail.com" };
    expect(await destino("/privacidad")).toBeNull();
    expect(signOut).toHaveBeenCalledOnce();
    expect(await destino("/")).toBe("https://pluma.test/login?error=dominio");
  });
});
