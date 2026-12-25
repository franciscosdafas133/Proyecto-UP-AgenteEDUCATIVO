import { beforeEach, describe, expect, it, vi } from "vitest";
import { GALLETA_BOTON, GALLETA_FRANJA, GALLETA_PROPIA, modoPrueba, porConversacion, SALA } from "./probador";

// Supabase inventado: cada sesión es su token, y la base responde según de quién es ese token.
let galletas: Record<string, string> = {};
let actual: string | null = null;
let propias: Record<string, string> = {};
let permiso: Record<string, "si" | "no"> = {};
let enlaceDe = "";
let red = true;
const generateLink = vi.fn();
const verifyOtp = vi.fn();
const cerrados: string[] = [];
const ALUMNO = "id-alumno-3";
const DOCENTE = "id-docente";

vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (n: string) => n in galletas ? { name: n, value: galletas[n] } : undefined,
    has: (n: string) => n in galletas,
    set: (n: string, v: string, o: object) => { expect(o).toMatchObject({ httpOnly: true, sameSite: "lax" }); galletas[n] = v; },
    delete: (n: string) => { delete galletas[n]; },
  }),
}));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: {
      getSession: async () => ({ data: { session: actual ? { access_token: actual, refresh_token: `r-${actual}` } : null } }),
      setSession: async (s: { access_token: string }) => { actual = s.access_token; return { error: null }; },
      signOut: async (o?: { scope: string }) => {
        // Como Supabase: sin red, el cierre en todos los equipos no borra la sesión de este.
        if (!red && o?.scope !== "local") return { error: new Error("sin red") };
        cerrados.push(actual!);
        actual = null;
        return { error: null };
      },
      verifyOtp,
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({ auth: { admin: {
    getUserById: async (id: string) => ({ data: { user: { id, email: `${id}@inventado` } } }), generateLink,
  } } }),
}));
vi.mock("@supabase/supabase-js", async (original) => {
  const { AuthRetryableFetchError } = await original<typeof import("@supabase/supabase-js")>();
  return {
    isAuthRetryableFetchError: (e: unknown) => e instanceof AuthRetryableFetchError,
    createClient: () => {
      let yo = "";
      return {
        auth: {
          setSession: async (s: { access_token: string; refresh_token: string }) => {
            if (s.access_token === "roto") throw new SyntaxError("roto");
            if (!red) return { data: { session: null }, error: new AuthRetryableFetchError("sin red", 0) };
            yo = propias[s.refresh_token] ?? "";
            return yo ? { data: { session: { access_token: yo, refresh_token: `r-${yo}` } }, error: null }
              : { data: { session: null }, error: new Error("vencida") };
          },
          signOut: async () => { cerrados.push(yo); return { error: null }; },
        },
        rpc: async (_f: string, { p_numero }: { p_numero: number }) => {
          if (permiso[yo] !== "si") return { data: null, error: { code: "42501" } };
          return { data: p_numero === 0 ? [{ user_id: DOCENTE, nombre: null }] : p_numero === 3 ? [{ user_id: ALUMNO, nombre: "Ana Inventada" }] : [], error: null };
        },
      };
    },
  };
});

import { POST as salir } from "@/app/auth/salir/route";
import { terminarPrueba } from "@/app/pruebas/acciones";
import { abrirSimulado, volverAPropia } from "./probador-servidor";

const guardada = (quien: string) => JSON.stringify([quien, `r-${quien}`]);

beforeEach(() => {
  galletas = {};
  actual = "profe";
  propias = { "r-profe": "profe", "r-alumno": "alumno" };
  permiso = { profe: "si" };
  enlaceDe = "";
  red = true;
  cerrados.length = 0;
  generateLink.mockReset().mockImplementation(async ({ email }: { email: string }) => {
    const id = enlaceDe || email.split("@")[0];
    return { data: { user: { id }, properties: { hashed_token: `h-${id}` } }, error: null };
  });
  verifyOtp.mockReset().mockImplementation(async ({ token_hash }: { token_hash: string }) => { actual = token_hash.slice(2); return { error: null }; });
  vi.spyOn(console, "error").mockImplementation(() => {});
});

describe("cambiar de cuenta", () => {
  it("abre al alumno, pasa a la sala y vuelve sin entrar otra vez", async () => {
    expect(await abrirSimulado(3)).toBe("/");
    expect(actual).toBe(ALUMNO);
    expect(galletas).toEqual({ [GALLETA_PROPIA]: guardada("profe"), [GALLETA_FRANJA]: "Ana Inventada" });
    expect(await abrirSimulado(0)).toBe("/docente");
    expect(actual).toBe(DOCENTE);
    expect(galletas).toEqual({ [GALLETA_PROPIA]: guardada("profe"), [GALLETA_FRANJA]: SALA });
    expect(await volverAPropia()).toBe("/pruebas");
    expect(actual).toBe("profe");
    expect(galletas).toEqual({});
  });

  it("sin permiso no se crea ningún enlace, tampoco con las galletas escritas a mano", async () => {
    actual = "alumno";
    expect(await abrirSimulado(3)).toBe("/");
    galletas = { [GALLETA_FRANJA]: "Ana Inventada", [GALLETA_PROPIA]: guardada("alumno") };
    expect(await abrirSimulado(3)).toBe("/");
    expect(generateLink).not.toHaveBeenCalled();
    expect(actual).toBe("alumno");
  });

  it("a quien se le quitó el permiso mientras probaba no cambia de cuenta, pero vuelve a la suya", async () => {
    galletas = { [GALLETA_BOTON]: "1" };
    await abrirSimulado(3);
    expect(galletas).toHaveProperty(GALLETA_BOTON);
    permiso = {};
    expect(await abrirSimulado(0)).toBe("/");
    expect(actual).toBe(ALUMNO);
    expect(galletas).not.toHaveProperty(GALLETA_BOTON);
    expect(await volverAPropia()).toBe("/pruebas");
  });

  it("una galleta dañada o una sesión vencida pide entrar otra vez y no deja nada abierto", async () => {
    for (const valor of ["{", "null", "[]", guardada("ajena"), guardada("roto")]) {
      actual = ALUMNO;
      galletas = { [GALLETA_PROPIA]: valor, [GALLETA_FRANJA]: "Ana Inventada" };
      expect(await volverAPropia()).toBe("/login");
      expect(actual).toBeNull();
      expect(galletas).toEqual({});
    }
    expect(generateLink).not.toHaveBeenCalled();
  });

  it("si Supabase no responde se queda donde estaba, con la sesión propia guardada", async () => {
    await abrirSimulado(3);
    red = false;
    expect(await volverAPropia()).toBe("/");
    expect(await abrirSimulado(0)).toBe("/");
    expect(actual).toBe(ALUMNO);
    expect(galletas[GALLETA_PROPIA]).toBe(guardada("profe"));
  });

  it("guarda la sesión propia cuando Supabase la renueva", async () => {
    galletas = { [GALLETA_PROPIA]: JSON.stringify(["viejo", "r-viejo"]), [GALLETA_FRANJA]: SALA };
    propias["r-viejo"] = "profe";
    expect(await abrirSimulado(3)).toBe("/");
    expect(galletas[GALLETA_PROPIA]).toBe(guardada("profe"));
  });

  it("no abre nada si el alumno no existe, el enlace es de otra cuenta o el canje falla", async () => {
    expect(await abrirSimulado(5)).toBe("/pruebas?aviso=abrir");
    enlaceDe = "otra";
    expect(await abrirSimulado(3)).toBe("/pruebas?aviso=abrir");
    expect(verifyOtp).not.toHaveBeenCalled();
    enlaceDe = "";
    verifyOtp.mockResolvedValueOnce({ error: { code: "otp_expired" } });
    expect(await abrirSimulado(3)).toBe("/pruebas?aviso=abrir");
    expect(actual).toBe("profe");
    expect(galletas).toEqual({});
  });

  it("«volver» en una cuenta normal no la cierra", async () => {
    expect(await volverAPropia()).toBe("/");
    expect(actual).toBe("profe");
  });

  it.each([true, false])("«Salir» en una cuenta simulada la cierra y borra las tres galletas (con red: %s)", async (conRed) => {
    galletas = { [GALLETA_BOTON]: "1" };
    await abrirSimulado(3);
    red = conRed;
    const respuesta = await salir();
    expect([respuesta.status, respuesta.headers.get("location")]).toEqual([303, "/login"]);
    expect(cerrados).toEqual([ALUMNO]);
    expect(actual).toBeNull();
    // Mismos path, HttpOnly y SameSite que al crearlas. Expires no puede faltar: Next descarta un Max-Age=0 al juntar galletas.
    expect(respuesta.headers.getSetCookie()).toEqual([GALLETA_PROPIA, GALLETA_FRANJA, GALLETA_BOTON]
      .map((nombre) => `${nombre}=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; HttpOnly; SameSite=lax`));
  });

  it("si la sesión se cerró sin «Salir», cierra también la propia y no deja galletas", async () => {
    galletas = { [GALLETA_BOTON]: "1" };
    await abrirSimulado(3);
    await terminarPrueba();
    expect(cerrados).toEqual(["profe"]);
    expect(galletas).toEqual({});
  });
});

describe("la franja", () => {
  const sesion = { name: "sb-inventado-auth-token.0", value: "x" };
  it.each([
    ["una cuenta normal", [sesion], null],
    ["sin sesión", [], null],
    ["un alumno simulado", [sesion, { name: GALLETA_FRANJA, value: "Ana" }, { name: GALLETA_PROPIA, value: "x" }], { nombre: "Ana" }],
    ["la sala", [sesion, { name: GALLETA_FRANJA, value: SALA }], { nombre: null }],
    ["quien puede probar, en su cuenta", [sesion, { name: GALLETA_BOTON, value: "1" }], "boton"],
    ["quien puede probar, en una simulada", [sesion, { name: GALLETA_BOTON, value: "1" }, { name: GALLETA_FRANJA, value: "Ana" }], { nombre: "Ana" }],
    ["la marca sin sesión", [{ name: GALLETA_BOTON, value: "1" }], "terminar"],
    ["una sesión cerrada sin «Salir»", [{ ...sesion, value: "" }, { name: "sb-inventado-auth-token-code-verifier", value: "x" }, { name: GALLETA_PROPIA, value: "x" }], "terminar"],
  ])("%s", (_caso, lista, esperado) => expect(modoPrueba(lista)).toEqual(esperado));
});

it("ordena las conversaciones de la más reciente a la más antigua y sus mensajes al revés", () => {
  const turno = (sesion_id: string, turno_id: string) => ({ sesion_id, turno_id, rol: "user", texto: "", creado: "" });
  expect(porConversacion([turno("b", "4"), turno("a", "3"), turno("b", "2"), turno("a", "1")]).map((c) => c.map((t) => t.turno_id)))
    .toEqual([["2", "4"], ["1", "3"]]);
});
