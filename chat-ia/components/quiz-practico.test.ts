// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import QuizPractico from "./QuizPractico";

let contenedor: HTMLDivElement;
let raiz: Root;
let enviado: Record<string, unknown> | undefined;

async function abrir(pedido: string, proxima: string | null) {
  vi.stubGlobal("fetch", vi.fn(async (_: string, opciones: RequestInit = {}) => {
    if (opciones.method !== "POST") return Response.json({ intentos: [], proxima });
    enviado = JSON.parse(String(opciones.body));
    return Response.json({ error: "Elige un tema que entre en el quiz." }, { status: 422 });
  }));
  await act(async () => raiz.render(h(QuizPractico, { pedido, onSalir: vi.fn() })));
}
const opciones = () => [...contenedor.querySelectorAll(".quiz-modo")].map((o) => o.textContent);
const marcada = () => contenedor.querySelector("input[name=modo]:checked")?.closest("label")?.textContent;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  enviado = undefined;
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

it("ofrece las cinco evaluaciones con su fecha y la próxima primero", async () => {
  await abrir("", "parcial");
  expect(opciones()).toEqual([
    "Por tema",
    "Simulacro del parcial · 22 de enero · Próxima",
    "Simulacro de la Práctica 2 · 2 de febrero",
    "Simulacro de la Práctica 3 · 9 de febrero",
    "Simulacro del final · 17 de febrero",
    "Simulacro de la Práctica 1 · 13 de enero",
  ]);
  expect(contenedor.textContent).not.toContain("no incluye redacción");
});

it("al pedir «PC1» en el chat arma el simulacro de la Práctica 1 y dice qué no trae", async () => {
  await abrir("PC1", "practica-1");
  expect(marcada()).toBe("Simulacro de la Práctica 1 · 13 de enero · Próxima");
  expect(contenedor.textContent).toContain("no incluye redacción ni análisis sintáctico");
  await act(async () => contenedor.querySelector("form")!.requestSubmit());
  expect(enviado).toMatchObject({ accion: "armar", modo: "practica-1" });
});
