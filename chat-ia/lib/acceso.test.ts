import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { comprobarAcceso } from "@/lib/acceso";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import { updateSession } from "@/lib/supabase/middleware";

type Respuesta = { error: { code: string; message: string } | null };
const PASA: Respuesta = { error: null };
const FUERA: Respuesta = { error: { code: "42501", message: "no inscrito" } };
const CAIDA: Respuesta = { error: { code: "", message: "TypeError: fetch failed" } };

let usuario: { id: string; email: string } | null;
let base: () => Promise<Respuesta>;
let identidad: () => Promise<void>;
let renueva: boolean;
const rpc = vi.fn((_funcion: string) => ({ abortSignal: () => base() }));

vi.mock("@supabase/ssr", () => ({
  createServerClient: (_url: string, _clave: string, opciones: {
    cookies: { setAll: (c: { name: string; value: string; options: object }[]) => void };
  }) => ({
    auth: {
      getUser: async () => {
        await identidad();
        if (renueva) opciones.cookies.setAll([{ name: "sb-token", value: "nuevo", options: {} }]);
        return { data: { user: usuario } };
      },
    },
    rpc,
  }),
}));

const pedir = (ruta: string, galletas = "sb-token=viejo") =>
  updateSession(new NextRequest(`https://pluma.test${ruta}`, { headers: galletas ? { cookie: galletas } : {} }));

beforeEach(() => {
  usuario = { id: "u1", email: "ajena@alum.up.edu.pe" };
  base = async () => PASA;
  identidad = async () => {};
  renueva = false;
  rpc.mockClear();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});
afterEach(() => { vi.restoreAllMocks(); });

describe("comprobarAcceso", () => {
  const con = (respuesta: () => Promise<Respuesta>) => {
    base = respuesta;
    return comprobarAcceso({ rpc } as unknown as Parameters<typeof comprobarAcceso>[0]);
  };

  it.each([
    ["la base la deja pasar", PASA, "pasa"],
    ["no está en la lista", FUERA, "fuera"],
    ["la base todavía no tiene la función", { error: { code: "PGRST202", message: "no existe" } }, "pasa"],
    ["otro permiso falla", { error: { code: "42501", message: "permission denied for function exigir_inscrito" } }, "sin respuesta"],
    ["la base está caída", CAIDA, "sin respuesta"],
  ] as const)("si %s", async (_caso, respuesta, esperado) => {
    expect(await con(async () => respuesta)).toBe(esperado);
  });

  it("espera a la base 5 segundos como máximo", async () => {
    const limite = vi.spyOn(AbortSignal, "timeout");
    await con(async () => PASA);
    expect(limite).toHaveBeenCalledExactlyOnceWith(5_000);
  });

  it("si la llamada revienta, no pasa ni queda como no inscrita", async () => {
    expect(await con(async () => { throw new Error("corte"); })).toBe("sin respuesta");
  });
});

describe("el middleware con una cuenta de la universidad", () => {
  it("inscrita, sigue a la página y a la ruta", async () => {
    for (const ruta of ["/", "/api/chat"]) expect((await pedir(ruta)).headers.get("x-middleware-next")).toBe("1");
    expect(rpc).toHaveBeenCalledWith("exigir_inscrito");
  });

  it("no inscrita, la página lleva a /sin-acceso y la ruta de datos responde 403", async () => {
    base = async () => FUERA;
    const pagina = await pedir("/quiz?id=7");
    expect(pagina.headers.get("location")).toBe("https://pluma.test/sin-acceso");
    expect(pagina.headers.get("cache-control")).toBe("no-store");
    const datos = await pedir("/api/quiz");
    expect(datos.status).toBe(403);
    expect(await datos.json()).toEqual({ error: "inscripcion" });
  });

  it("si la base no contesta, pide intentar otra vez y no abre el paso", async () => {
    base = async () => CAIDA;
    expect((await pedir("/")).headers.get("location")).toBe("https://pluma.test/sin-acceso");
    const datos = await pedir("/api/chat");
    expect(datos.status).toBe(503);
    expect((await datos.json()).error).toContain("Inténtalo otra vez");
  });

  it("al rechazar no pierde la sesión recién renovada ni la página que pidió", async () => {
    renueva = true;
    base = async () => FUERA;
    for (const ruta of ["/prueba", "/api/historial"]) {
      const respuesta = await pedir(ruta, `sb-token=viejo; ${GALLETA_DESTINO}=%2Fprueba`);
      expect(respuesta.cookies.get("sb-token")?.value).toBe("nuevo");
      expect(respuesta.cookies.has(GALLETA_DESTINO)).toBe(false);
    }
  });

  it("puede ver /sin-acceso, la política y salir sin dar vueltas", async () => {
    base = async () => FUERA;
    for (const ruta of ["/sin-acceso", "/privacidad", "/login", "/auth/salir"]) {
      expect((await pedir(ruta)).headers.get("location")).toBeNull();
    }
    expect(rpc).not.toHaveBeenCalled();
  });

  it("pregunta a la vez que comprueba la identidad, no después", async () => {
    let seguir = () => {};
    identidad = () => new Promise((listo) => { seguir = listo; });
    const respuesta = pedir("/api/chat");
    expect(rpc).toHaveBeenCalledOnce();
    seguir();
    await respuesta;
    expect(rpc).toHaveBeenCalledOnce();
  });

  it("sin sesión, pide entrar aunque la base falle", async () => {
    usuario = null;
    base = async () => CAIDA;
    expect((await pedir("/")).headers.get("location")).toBe("https://pluma.test/login");
    expect((await pedir("/sin-acceso")).headers.get("location")).toBe("https://pluma.test/login");
  });
});
