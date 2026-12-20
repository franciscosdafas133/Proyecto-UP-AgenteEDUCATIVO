import { describe, expect, it } from "vitest";
import config from "@/next.config";
import { crearNonce, politicaCsp } from "@/lib/csp";

describe("cabeceras de seguridad", () => {
  it("no anuncia Next y manda las cabeceras fijas en todas las rutas", async () => {
    expect(config.poweredByHeader).toBe(false);
    const reglas = await config.headers!();
    const todas = reglas.find((r) => r.source === "/:path*");
    const mapa = Object.fromEntries(todas!.headers.map((h) => [h.key, h.value]));
    expect(mapa["Strict-Transport-Security"]).toBe("max-age=63072000; includeSubDomains");
    expect(mapa["X-Content-Type-Options"]).toBe("nosniff");
    expect(mapa["Permissions-Policy"]).toBe("camera=(), microphone=(), geolocation=(), payment=()");
  });

  it("la CSP no está en next.config: la pone el middleware con nonce (una sola CSP)", async () => {
    const reglas = await config.headers!();
    const claves = reglas.flatMap((r) => r.headers.map((h) => h.key.toLowerCase()));
    expect(claves).not.toContain("content-security-policy");
  });

  it("la CSP de producción solo permite scripts con nonce", () => {
    const nonce = crearNonce();
    expect(nonce).toMatch(/^[A-Za-z0-9+/]{22}==$/);
    expect(crearNonce()).not.toBe(nonce);
    const csp = politicaCsp(nonce, false);
    expect(csp).toContain(`script-src 'self' 'nonce-${nonce}' 'strict-dynamic';`);
    expect(csp).not.toMatch(/script-src[^;]*unsafe-inline/);
    for (const directiva of [
      "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
      "connect-src 'self' https://*.supabase.co", "worker-src 'self' blob:", "img-src 'self' data: blob:",
    ]) {
      expect(csp).toContain(directiva);
    }
  });
});
