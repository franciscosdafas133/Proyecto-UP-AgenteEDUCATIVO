// @vitest-environment jsdom
// Prueba sellada de T2. La copia revisar.py y la borra al terminar. No se edita ni se sube al repositorio.
import { act, createElement as h } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import QuizPractico from "./QuizPractico";

it("la pantalla del simulacro ya no dice que falta el análisis sintáctico, y sigue avisando de la redacción", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ intentos: [], proxima: "practica-3" })));
  const contenedor = document.body.appendChild(document.createElement("div"));
  const raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(QuizPractico, { pedido: "PC3", onSalir: vi.fn() })));
  expect(contenedor.textContent).toContain("20 puntos");
  expect(contenedor.textContent).not.toMatch(/an[aá]lisis sint[aá]ctico/i);
  expect(contenedor.textContent).toMatch(/no incluye redacci[oó]n/i);
  await act(async () => raiz.unmount());
});
