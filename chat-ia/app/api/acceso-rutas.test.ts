import { readdirSync } from "node:fs";
import path from "node:path";
import { NextRequest } from "next/server";
import { describe, expect, it, vi } from "vitest";
import { config, middleware } from "@/middleware";

// Recorre app/: una página o ruta nueva queda cubierta sin agregarla aquí.
vi.mock("@supabase/ssr", () => ({
  createServerClient: () => ({
    auth: { getUser: async () => ({ data: { user: { id: "u1", email: "ajena@alum.up.edu.pe" } } }) },
    rpc: () => ({ abortSignal: async () => ({ error: { code: "42501", message: "no inscrito" } }) }),
  }),
}));

const APP = path.resolve(__dirname, "..");
const archivos = readdirSync(APP, { recursive: true }).map(String);
const rutas = (nombre: string) => archivos.filter((a) => path.basename(a) === nombre)
  .map((a) => `/${path.dirname(a)}`.replace(/^\/\.$/, "/").replace(/\[\w+\]/g, "3"));

const ABIERTAS = [
  "/api/auth/reenviar", "/api/health", "/api/ready", "/auth/callback", "/auth/salir", "/login", "/login/demo", "/privacidad", "/sin-acceso",
];

describe("quien no está inscrito", () => {
  const todas = [...rutas("route.ts"), ...rutas("page.tsx")];

  it("solo abre lo que no usa EDÜKA", async () => {
    expect(todas).toEqual(expect.arrayContaining(["/", "/api/chat", "/api/historial", "/api/quiz", "/api/valoracion"]));
    const abiertas: string[] = [];
    for (const ruta of todas) {
      expect(ruta).toMatch(new RegExp(`^${config.matcher[0]}$`));
      for (const method of ["GET", "POST"]) {
        const respuesta = await middleware(new NextRequest(`https://pluma.test${ruta}`, { method, headers: { cookie: "sb-token=x" } }));
        const cerrada = ruta.startsWith("/api/") ? respuesta.status === 403
          : respuesta.headers.get("location") === "https://pluma.test/sin-acceso";
        if (!cerrada) abiertas.push(ruta);
      }
    }
    expect([...new Set(abiertas)].sort()).toEqual(ABIERTAS);
  });
});
