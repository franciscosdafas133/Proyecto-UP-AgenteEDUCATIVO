import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SinAcceso from "./page";

let usuario: { email: string } | null;
let error: { code: string; message: string } | null;

vi.mock("next/navigation", () => ({ redirect: (a: string) => { throw new Error(`redirect ${a}`); } }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: usuario } }) },
    rpc: () => ({ abortSignal: async () => ({ error }) }),
  }),
}));

const pagina = async () => renderToStaticMarkup(await SinAcceso());

describe("/sin-acceso", () => {
  beforeEach(() => {
    usuario = { email: "ajena@alum.up.edu.pe" };
    error = { code: "42501", message: "no inscrito" };
  });

  it("dice con qué correo entró, que no está en la lista y que avise, y deja reintentar o salir", async () => {
    const html = await pagina();
    expect(html).toContain("ajena@alum.up.edu.pe");
    expect(html).toContain("no está en la lista de la clase. Avisa a tu docente.");
    expect(html).toContain('action="/"');
    expect(html).toContain('action="/auth/salir"');
  });

  it("si la base no contesta, pide intentar otra vez y no dice que no está inscrito", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    error = { code: "", message: "fetch failed" };
    const html = await pagina();
    expect(html).toContain("Inténtalo otra vez.");
    expect(html).not.toMatch(/lista|docente/);
    expect(html).toContain('action="/auth/salir"');
  });

  it("al agregar su correo, vuelve a la portada", async () => {
    error = null;
    await expect(pagina()).rejects.toThrow("redirect /");
  });

  it("sin sesión, pide entrar", async () => {
    usuario = null;
    await expect(pagina()).rejects.toThrow("redirect /login");
  });
});
