import { beforeEach, expect, it, vi } from "vitest";
import Consentimiento from "@/components/Consentimiento";
import PruebaEntrada from "@/components/PruebaEntrada";

let cuenta: { user: { id: string } | null; perfil: unknown };
const VIGENTE = "2027-inventada";
vi.mock("@/lib/perfil", () => ({ VERSION_AVISO: "2027-inventada", obtenerPerfil: async () => cuenta }));
vi.mock("next/navigation", () => ({ redirect: (a: string) => { throw new Error(`redirige a ${a}`); } }));
vi.mock("@/components/Consentimiento", () => ({ default: () => null }));
vi.mock("@/components/PruebaEntrada", () => ({ default: () => null }));

import PruebaPage from "./page";

const alumno = (version: string | null) => ({ rol: "alumno", consentimiento_en: version && "2027-01-04", consentimiento_version: version });
beforeEach(() => { cuenta = { user: { id: "x" }, perfil: alumno(VIGENTE) }; });

it("sin sesión manda a entrar", async () => {
  cuenta = { user: null, perfil: null };
  await expect(PruebaPage()).rejects.toThrow("redirige a /login");
});

it("sin el aviso vigente muestra el aviso, no la prueba", async () => {
  for (const perfil of [null, alumno(null), alumno("vieja")]) {
    cuenta.perfil = perfil;
    expect((await PruebaPage()).type).toBe(Consentimiento);
  }
});

it("con sesión y aviso abre la prueba; la cuenta docente también, para ensayar", async () => {
  expect((await PruebaPage()).type).toBe(PruebaEntrada);
  cuenta.perfil = { rol: "docente" };
  expect((await PruebaPage()).type).toBe(PruebaEntrada);
});
