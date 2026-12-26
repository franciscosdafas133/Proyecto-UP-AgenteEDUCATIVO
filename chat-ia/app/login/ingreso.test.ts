import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import LoginDemoPage from "./demo/page";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import MarcoIngreso from "./layout";
import LoginPage from "./page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));
let galletas: Record<string, string> = {};
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (nombre: string) => nombre in galletas ? { name: nombre, value: galletas[nombre] } : undefined }),
}));
vi.mock("@/lib/supabase/client", () => ({ createClient: vi.fn() }));

async function login(error?: string) {
  const pagina = await LoginPage({ searchParams: Promise.resolve(error ? { error } : {}) });
  return renderToStaticMarkup(h(MarcoIngreso, null, pagina));
}

describe("/login", () => {
  it("solo ofrece entrar con Google", async () => {
    const html = await login();
    expect(html.match(/<button/g)).toHaveLength(1);
    expect(html).toContain("Entrar con Google");
    expect(html).not.toMatch(/<input|<form|contraseña|demostración/i);
  });

  it("solo enlaza la política, no el ingreso de prueba", async () => {
    const html = await login();
    expect([...html.matchAll(/<a\b[^>]*?href="([^"]*)"/g)].map(([, destino]) => destino)).toEqual(["/privacidad"]);
    expect(html.match(/<a\b/g)).toHaveLength(1);
    expect(html).toMatch(/<a [^>]*href="\/privacidad"[^>]*>Términos y condiciones<\/a>/);
  });

  it("ninguna pantalla lleva al ingreso de prueba", () => {
    const raiz = path.resolve(__dirname, "../..");
    const pantallas = ["app", "components"].flatMap((carpeta) =>
      readdirSync(path.join(raiz, carpeta), { recursive: true, encoding: "utf8" }).map((archivo) => path.join(carpeta, archivo)))
      .filter((archivo) => /\.tsx?$/.test(archivo) && !/\.test\.tsx?$/.test(archivo));
    expect(pantallas).toContain(path.join("app", "login", "formulario.tsx"));
    expect(pantallas.filter((archivo) => readFileSync(path.join(raiz, archivo), "utf8").includes("login/demo"))).toEqual([]);
  });

  it("si falla el alta, no le dice a una cuenta de la universidad que use su cuenta UP", async () => {
    const estado = /role="status"[^>]*>([^<]*)</.exec(await login("alta"))?.[1];
    expect(estado).toContain("No pudimos crear tu cuenta");
    expect(estado).not.toMatch(/usa tu/i);
  });

  it("si la cuenta es de otro dominio, pide la de la universidad", async () => {
    expect(/role="status"[^>]*>([^<]*)</.exec(await login("dominio"))?.[1]).toMatch(/^Usa tu cuenta/);
  });
});

describe("/login/demo", () => {
  it.each([[undefined, "/"], ["/prueba", "/prueba"], ["https://malo.com", "/"], ["//malo.com", "/"]])(
    "si se pidió %s, después de entrar lleva a %s", async (pedido, destino) => {
      galletas = pedido ? { [GALLETA_DESTINO]: pedido } : {};
      expect((await LoginDemoPage()).props).toEqual({ destino });
    });

  it("conserva el ingreso con correo y contraseña", async () => {
    const html = renderToStaticMarkup(h(MarcoIngreso, null, await LoginDemoPage()));
    expect(html).toContain('type="email"');
    expect(html).toContain('type="password"');
    expect(html).not.toContain("Entrar con Google");
  });
});
