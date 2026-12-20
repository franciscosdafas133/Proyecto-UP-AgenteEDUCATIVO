import { describe, expect, it } from "vitest";
import config from "@/next.config";

describe("cabeceras de seguridad", () => {
  it("no anuncia Next y manda las cabeceras en todas las rutas", async () => {
    expect(config.poweredByHeader).toBe(false);
    const reglas = await config.headers!();
    const todas = reglas.find((r) => r.source === "/:path*");
    const mapa = Object.fromEntries(todas!.headers.map((h) => [h.key, h.value]));
    expect(mapa["Strict-Transport-Security"]).toBe("max-age=63072000; includeSubDomains");
    expect(mapa["X-Content-Type-Options"]).toBe("nosniff");
    expect(mapa["Permissions-Policy"]).toBe("camera=(), microphone=(), geolocation=(), payment=()");
    const csp = mapa["Content-Security-Policy"];
    for (const directiva of [
      "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
      "connect-src 'self' https://*.supabase.co", "worker-src 'self' blob:", "img-src 'self' data: blob:",
    ]) {
      expect(csp).toContain(directiva);
    }
  });
});
