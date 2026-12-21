import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

// T20: cada respuesta del middleware lleva una sola CSP con un nonce nuevo, y la
// petición que sigue a Next lleva el mismo nonce (x-nonce y content-security-policy).

let usuario: { id: string; email: string } | null = null;

vi.mock("@supabase/ssr", () => ({
  createServerClient: () => ({
    auth: {
      getUser: async () => ({ data: { user: usuario } }),
      signOut: async () => ({ error: null }),
    },
  }),
}));

const NONCE = /'nonce-([A-Za-z0-9+/]+={0,2})'/;

function scriptSrc(csp: string): string {
  return csp.split(";").map((d) => d.trim()).find((d) => d.startsWith("script-src"))!;
}

async function pasar(ruta: string) {
  const { middleware } = await import("@/middleware");
  return middleware(new NextRequest(`https://pluma.test${ruta}`));
}

describe("middleware: CSP con nonce", () => {
  beforeEach(() => {
    usuario = null;
    vi.unstubAllEnvs();
  });

  it("en /login manda la CSP sin 'unsafe-inline' en script-src y pasa el nonce a Next", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const respuesta = await pasar("/login");
    const csp = respuesta.headers.get("Content-Security-Policy")!;
    const script = scriptSrc(csp);
    expect(script).toMatch(/^script-src 'self' 'nonce-[A-Za-z0-9+/]+={0,2}' 'strict-dynamic'$/);
    expect(script).not.toContain("unsafe-inline");
    expect(script).not.toContain("unsafe-eval");
    const nonce = NONCE.exec(csp)![1];
    expect(respuesta.headers.get("x-middleware-request-x-nonce")).toBe(nonce);
    expect(respuesta.headers.get("x-middleware-request-content-security-policy")).toBe(csp);
    for (const directiva of [
      "default-src 'self'", "style-src 'self' 'unsafe-inline'", "img-src 'self' data: blob:",
      "worker-src 'self' blob:", "connect-src 'self' https://*.supabase.co", "object-src 'none'",
      "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
    ]) {
      expect(csp).toContain(directiva);
    }
  });

  it("el nonce cambia en cada petición", async () => {
    const a = (await pasar("/login")).headers.get("Content-Security-Policy")!;
    const b = (await pasar("/login")).headers.get("Content-Security-Policy")!;
    expect(NONCE.exec(a)![1]).not.toBe(NONCE.exec(b)![1]);
  });

  it("también va en /api/health, /auth/* y en la redirección a /login", async () => {
    for (const ruta of ["/api/health", "/auth/callback"]) {
      expect((await pasar(ruta)).headers.get("Content-Security-Policy")).toMatch(NONCE);
    }
    const redireccion = await pasar("/");
    expect(redireccion.status).toBe(307);
    expect(redireccion.headers.get("location")).toBe("https://pluma.test/login");
    expect(redireccion.headers.get("Content-Security-Policy")).toMatch(NONCE);
  });

  it("no cambia las decisiones de acceso: con sesión de la UP pasa a la página", async () => {
    usuario = { id: "u1", email: "alumno@alum.up.edu.pe" };
    const respuesta = await pasar("/");
    expect(respuesta.headers.get("location")).toBeNull();
    expect(respuesta.headers.get("x-middleware-next")).toBe("1");
    expect(respuesta.headers.get("Content-Security-Policy")).toMatch(NONCE);
  });

  it("en desarrollo conserva 'unsafe-eval' para la recarga en caliente", async () => {
    vi.stubEnv("NODE_ENV", "development");
    const script = scriptSrc((await pasar("/login")).headers.get("Content-Security-Policy")!);
    expect(script).toContain("'unsafe-eval'");
    expect(script).not.toContain("unsafe-inline");
  });
});
