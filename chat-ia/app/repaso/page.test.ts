import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { quizPorTema } from "@/lib/quiz-por-tema";
import type { DatosRepaso } from "@/lib/repaso";
import Repaso from "./page";

const mocks = vi.hoisted(() => ({ datos: null as DatosRepaso | null }));

vi.mock("next/navigation", () => ({ redirect: (a: string) => { throw new Error(`redirige a ${a}`); } }));
vi.mock("@/components/Sugerencia", () => ({ BotonSugerencia: () => null }));
vi.mock("@/lib/perfil", () => ({ obtenerPerfil: async () => ({ user: { id: "u1" }, perfil: { rol: "alumno" } }) }));
vi.mock("@/lib/aviso", () => ({ avisoVigente: () => true }));
vi.mock("@/lib/supabase/server", () => ({ createClient: async () => ({}) }));
vi.mock("@/lib/repaso", async (original) => ({
  ...await original<typeof import("@/lib/repaso")>(),
  cargarRepaso: async () => mocks.datos,
}));

/** La página de quien respondió en un quiz de comas preguntas con esos puntos sobre `maximo`. */
async function pagina(maximo: number, puntos: number[]) {
  mocks.datos = {
    turnos: [], pruebas: { total: 0, temas: [] }, errores: [], practicas: [], vistos: ["coma"],
    quizzes: [{ id: "q1", titulo: "Quiz", terminado: true, puntaje: "" }],
    quizTemas: quizPorTema([{
      entregado: true,
      respuestas: Object.fromEntries(puntos.map((_, i) => [`p${i}`, { 0: "x" }])),
      resultados: puntos.map((p, i) => ({ id: `p${i}`, tema: "coma", puntos: p, maximo })),
    }]),
  };
  return renderToStaticMarkup(await Repaso() as ReactElement);
}

describe("«Para practicar ahora» con puntaje parcial", () => {
  it("dos respuestas con la mitad del puntaje se recomiendan con su porcentaje y su origen", async () => {
    expect(await pagina(2, [1, 1])).toContain("Acertaste el 50 % en tus pruebas y quizzes (1 de 2). Repasa ");
  });

  it("dos respuestas con 3/4 del puntaje no se recomiendan", async () => {
    expect(await pagina(4, [3, 3])).not.toContain("Para practicar ahora");
  });

  it("los decimales salen con el formato de los puntajes, sin arrastrar errores", async () => {
    expect(await pagina(1, [0.1, 0.2, 0.3])).toContain("(0.6 de 3)");
    expect(await pagina(3, [2, 2, 1, 2])).toContain("Acertaste el 58 % en tus pruebas y quizzes (2.33 de 4)");
  });
});
