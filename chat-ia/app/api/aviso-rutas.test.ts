import { beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";
import { TEMAS } from "@/lib/temas";

// Práctica, quiz y foto no llaman al motor ni guardan nada sin el aviso vigente (ADAT-01).
const pedirJSON = vi.fn();
const crearServicio = vi.fn();
let perfil: Record<string, unknown> | null;

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  usarServidor: () => true,
}));

vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => crearServicio(),
}));

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => {
    const nodo = {
      select: () => nodo,
      eq: () => nodo,
      maybeSingle: async () => ({ data: perfil, error: null }),
    };
    return {
      auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) },
      from: () => nodo,
    };
  },
}));

function pedido(ruta: string, cuerpo: unknown) {
  return new Request(`http://localhost/api/${ruta}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
  });
}

const casos = [
  { ruta: "práctica", llamar: async () => (await import("./practica/route")).POST(pedido("practica", { accion: "iniciar", temaId: TEMAS[0].id })) },
  { ruta: "quiz", llamar: async () => (await import("./quiz/route")).POST(pedido("quiz", { accion: "armar", modo: "temas", temas: [TEMAS[0].id] })) },
  {
    ruta: "foto",
    llamar: async () => (await import("./foto/route")).POST(new Request("http://localhost/api/foto", {
      method: "POST", headers: { "Content-Type": "image/jpeg" }, body: new Uint8Array([0xff, 0xd8, 0xff, 0xe0]),
    })),
  },
  {
    ruta: "sugerencias",
    llamar: async () => (await import("./sugerencias/route")).POST(pedido("sugerencias", {
      pantalla: "chat", texto: "Sugerencia de prueba",
    })),
  },
];

describe("aviso en práctica, quiz, foto y sugerencias", () => {
  beforeEach(() => {
    pedirJSON.mockReset();
    crearServicio.mockReset();
    crearServicio.mockReturnValue(null);
  });

  for (const { ruta, llamar } of casos) {
    it(`${ruta}: responde 403 sin aceptación del aviso`, async () => {
      perfil = { rol: "alumno", consentimiento_en: null, consentimiento_version: null };
      const res = await llamar();
      expect(res.status).toBe(403);
      expect(await res.json()).toEqual({ error: "aviso" });
      expect(crearServicio).not.toHaveBeenCalled();
      expect(pedirJSON).not.toHaveBeenCalled();
    });

    it(`${ruta}: responde 403 con una versión anterior del aviso`, async () => {
      perfil = { rol: "alumno", consentimiento_en: "2026-12-02T00:00:00Z", consentimiento_version: "2026-12-02d" };
      const res = await llamar();
      expect(res.status).toBe(403);
      expect(pedirJSON).not.toHaveBeenCalled();
    });

    it(`${ruta}: con el aviso vigente pasa la guardia`, async () => {
      perfil = { rol: "alumno", consentimiento_en: "2026-12-06T00:00:00Z", consentimiento_version: VERSION_AVISO };
      const res = await llamar();
      // Sin clave de servicio la ruta sigue y responde «no disponible»: ya pasó la guardia.
      expect(res.status).toBe(503);
      expect(crearServicio).toHaveBeenCalled();
    });
  }
});
