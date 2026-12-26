import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { hoy } from "@/lib/calendario";
import type { Inicio } from "@/lib/inicio";
import { VERSION_AVISO } from "@/lib/perfil";
import { GALLETA_FECHA } from "@/lib/probador";

let esDemo = false;
let galletas: Record<string, string> = {};

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (n: string) => (n in galletas ? { name: n, value: galletas[n] } : undefined) }),
}));
vi.mock("next/navigation", () => ({
  redirect: (destino: string) => { throw new Error(`redirige a ${destino}`); },
}));
vi.mock("@/components/Chat", () => ({ default: () => null }));
vi.mock("@/components/Consentimiento", () => ({ default: () => null }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "u1" } } }) },
    from: () => ({
      select: () => ({
        eq: () => ({
          maybeSingle: async () => ({
            data: {
              rol: "alumno",
              es_demo: esDemo,
              consentimiento_en: "2026-12-06T00:00:00Z",
              consentimiento_version: VERSION_AVISO,
            },
            error: null,
          }),
        }),
      }),
    }),
  }),
}));

import Home from "./page";

async function inicioDeHome(): Promise<Inicio> {
  const vista = await Home();
  return (vista as ReactElement<{ inicio: Inicio }>).props.inicio;
}

describe("Home · fecha de prueba", () => {
  beforeEach(() => {
    esDemo = false;
    galletas = {};
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2027-01-20T15:00:00Z") });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("con cuenta de demostración y cookie del 12/1 usa 2027-01-12 en inicio.fecha", async () => {
    esDemo = true;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const inicio = await inicioDeHome();
    expect(inicio.fecha).toBe("2027-01-12");
  });

  it("con cuenta de demostración sigue la cookie elegida y sin cookie usa hoy", async () => {
    esDemo = true;
    expect((await inicioDeHome()).fecha).toBe(hoy());
    galletas[GALLETA_FECHA] = "2027-02-01";
    expect((await inicioDeHome()).fecha).toBe("2027-02-01");
  });

  it("con cuenta real ignora la cookie del 12/1 y usa hoy", async () => {
    esDemo = false;
    galletas[GALLETA_FECHA] = "2027-01-12";
    const inicio = await inicioDeHome();
    expect(inicio.fecha).toBe(hoy());
    expect(inicio.fecha).not.toBe("2027-01-12");
  });
});
