// @vitest-environment jsdom

import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import Practica from "./Practica";
import { TEMAS } from "@/lib/temas";
import type { Vista } from "@/lib/practica";

// TASK-61: salir sin frustrarse, retomar o empezar otra, y la escalera nueva.
let contenedor: HTMLDivElement;
let raiz: Root;

const vista = (extra: Partial<Vista> = {}): Vista => ({
  fase: "principal", tema: "Sujeto", caso: 2, total: 3, pregunta: "¿Cuál es el sujeto?", nivel: 0, niveles: [1, 2, 3, 4],
  ayuda: null, mensajes: [], ideas: [], acciones: ["responder", "ayuda", "no_se", "saltar"], ...extra,
});

function respuesta(cuerpo: unknown) {
  return new Response(JSON.stringify(cuerpo), { status: 200, headers: { "Content-Type": "application/json" } });
}

function botones() {
  return [...contenedor.querySelectorAll("button")].map((b) => b.textContent?.trim());
}

async function clic(texto: string) {
  const boton = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.trim() === texto);
  expect(boton, texto).toBeDefined();
  await act(async () => boton!.click());
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

// Con una práctica a medias, «abrir» la devuelve. Si no hay, el servidor responde practicaId null
// y el componente pide «iniciar».
async function abrir(primera: Vista, aMedias = true) {
  const fetch = vi.fn();
  if (!aMedias) fetch.mockImplementationOnce(async () => respuesta({ practicaId: null }));
  fetch.mockImplementationOnce(async () => respuesta({ practicaId: "p1", version: 3, vista: primera }));
  vi.stubGlobal("fetch", fetch);
  const onSalir = vi.fn();
  await act(async () => raiz.render(h(Practica, { tema: TEMAS[0], onSalir, onOtro: vi.fn(), onQuiz: vi.fn() })));
  return { fetch, onSalir };
}

it("con una práctica a medias pregunta si continuar o empezar otra", async () => {
  const { fetch } = await abrir(vista());
  expect(contenedor.textContent).toContain("Tienes una práctica a medias");
  expect(botones()).toEqual(expect.arrayContaining(["Continuar", "Empezar otra", "Volver al chat"]));
  fetch.mockResolvedValueOnce(respuesta({ practicaId: "p2", version: 1, vista: vista({ caso: 1 }) }));
  await clic("Empezar otra");
  expect(JSON.parse(fetch.mock.calls.at(-1)![1].body)).toMatchObject({ accion: "iniciar" });
  expect(contenedor.textContent).toContain("¿Cuál es el sujeto?");
});

it("continuar muestra el ejercicio con «Saltar este ejercicio» y «Volver al chat»", async () => {
  const { fetch, onSalir } = await abrir(vista());
  await clic("Continuar");
  expect(botones()).toEqual(expect.arrayContaining(["Saltar este ejercicio", "Volver al chat", "Pedir ayuda"]));
  fetch.mockResolvedValueOnce(respuesta({ practicaId: "p1", version: 4, vista: vista({ caso: 3 }) }));
  await clic("Saltar este ejercicio");
  expect(JSON.parse(fetch.mock.calls.at(-1)![1].body)).toMatchObject({ accion: "saltar", practicaId: "p1" });
  await clic("Volver al chat");
  expect(onSalir).toHaveBeenCalled();
});

it("una práctica nueva no pregunta; al terminar un ejercicio se puede seguir o volver al chat", async () => {
  await abrir(vista({ acciones: ["siguiente"], mensajes: [{ tipo: "ok", texto: "¡Bien!" }] }), false);
  expect(contenedor.textContent).not.toContain("a medias");
  expect(botones()).toEqual(expect.arrayContaining(["Siguiente ejercicio", "Volver al chat"]));
  expect(botones()).not.toContain("Probar otro parecido");
});

it("al acertar la pregunta principal también se puede probar otro parecido (TASK-67)", async () => {
  const { fetch } = await abrir(vista({ acciones: ["siguiente", "parecido"], mensajes: [{ tipo: "ok", texto: "¡Felicidades, terminaste este ejercicio!" }] }), false);
  expect(botones()).toEqual(expect.arrayContaining(["Siguiente ejercicio", "Probar otro parecido", "Volver al chat"]));
  fetch.mockResolvedValueOnce(respuesta({ practicaId: "p1", version: 4, vista: vista({ fase: "comprobacion" }) }));
  await clic("Probar otro parecido");
  expect(JSON.parse(fetch.mock.calls.at(-1)![1].body)).toMatchObject({ accion: "parecido", practicaId: "p1" });
});

it("la última ayuda muestra la respuesta y pide una analogía; las mini explicaciones se nombran", async () => {
  await abrir(vista({
    nivel: 4, ayuda: { nivel: 4, tipo: "respuesta", texto: "Las novelas concuerdan con el verbo.", pagina: 40 },
    acciones: ["responder", "saltar"],
  }), false);
  expect(contenedor.textContent).toContain("Las novelas concuerdan con el verbo.");
  expect(contenedor.textContent).toContain("explícamela con una analogía");
  expect(contenedor.querySelector("textarea")?.placeholder).toContain("analogía");
  expect(contenedor.textContent).not.toMatch(/material completo|Elige la que se parece/);
});

function pasosEscalera() {
  return [...contenedor.querySelectorAll<HTMLLIElement>("ol.practica-escalera > li")].map((li) => ({
    texto: li.querySelector(".practica-paso-texto")?.textContent?.trim(),
    nodo: li.querySelector(".practica-paso-nodo")?.textContent?.trim(),
    check: Boolean(li.querySelector(".practica-paso-nodo svg")),
    nodoOculto: li.querySelector(".practica-paso-nodo")?.getAttribute("aria-hidden"),
    estado: li.dataset.estado,
    activo: li.hasAttribute("data-activo"),
    fuera: li.hasAttribute("data-fuera"),
    alcanzado: li.hasAttribute("data-alcanzado"),
    superado: li.hasAttribute("data-superado"),
    current: li.getAttribute("aria-current"),
  }));
}

it("la escalera de pistas se muestra como línea de tiempo conectada en niveles 0, 2 y 4", async () => {
  await abrir(vista({ nivel: 0 }), false);
  expect(contenedor.querySelector("ol.practica-escalera")?.getAttribute("aria-label")).toBe("Ayuda 0 de 4");
  expect(contenedor.querySelector(".practica-ayuda-titulo")?.textContent).toBe("Camino de pistas");
  expect(contenedor.querySelector(".practica-ayuda-cuenta")?.textContent).toBe("Sin pistas aún");
  expect(pasosEscalera()).toEqual([
    { texto: "Una pregunta", nodo: "1", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
    { texto: "Más directa", nodo: "2", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
    { texto: "Completa la frase", nodo: "3", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
    { texto: "La respuesta", nodo: "4", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
  ]);

  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  await abrir(vista({ nivel: 2, ayuda: { nivel: 2, tipo: "pista", texto: "Fíjate en el verbo." } }), false);
  expect(contenedor.querySelector("ol.practica-escalera")?.getAttribute("aria-label")).toBe("Ayuda 2 de 4");
  expect(contenedor.querySelector(".practica-ayuda-cuenta")?.textContent).toBe("Paso 2 de 4");
  expect(pasosEscalera()).toEqual([
    { texto: "Una pregunta", nodo: "", check: true, nodoOculto: "true", estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { texto: "Más directa", nodo: "2", check: false, nodoOculto: "true", estado: "actual", activo: true, fuera: false, alcanzado: true, superado: false, current: "step" },
    { texto: "Completa la frase", nodo: "3", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
    { texto: "La respuesta", nodo: "4", check: false, nodoOculto: "true", estado: "pendiente", activo: false, fuera: false, alcanzado: false, superado: false, current: null },
  ]);

  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  await abrir(vista({ nivel: 4, ayuda: { nivel: 4, tipo: "respuesta", texto: "Concuerda con el verbo.", pagina: 12 } }), false);
  expect(contenedor.querySelector("ol.practica-escalera")?.getAttribute("aria-label")).toBe("Ayuda 4 de 4");
  expect(contenedor.querySelector(".practica-ayuda-cuenta")?.textContent).toBe("Paso 4 de 4");
  expect(pasosEscalera()).toEqual([
    { texto: "Una pregunta", nodo: "", check: true, nodoOculto: "true", estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { texto: "Más directa", nodo: "", check: true, nodoOculto: "true", estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { texto: "Completa la frase", nodo: "", check: true, nodoOculto: "true", estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { texto: "La respuesta", nodo: "4", check: false, nodoOculto: "true", estado: "actual", activo: true, fuera: false, alcanzado: true, superado: false, current: "step" },
  ]);
});

it("marca los niveles no disponibles como fuera sin romper la conexión de la línea de tiempo", async () => {
  await abrir(vista({ nivel: 2, niveles: [1, 2, 4] }), false);
  expect(pasosEscalera().map((p) => ({ estado: p.estado, activo: p.activo, fuera: p.fuera, current: p.current }))).toEqual([
    { estado: "hecho", activo: true, fuera: false, current: null },
    { estado: "actual", activo: true, fuera: false, current: "step" },
    { estado: "fuera", activo: false, fuera: true, current: null },
    { estado: "pendiente", activo: false, fuera: false, current: null },
  ]);

  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  await abrir(vista({ nivel: 4, niveles: [1, 2, 4] }), false);
  expect(pasosEscalera().map((p) => ({
    estado: p.estado, activo: p.activo, fuera: p.fuera, alcanzado: p.alcanzado, superado: p.superado, current: p.current,
  }))).toEqual([
    { estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { estado: "hecho", activo: true, fuera: false, alcanzado: true, superado: true, current: null },
    { estado: "fuera", activo: false, fuera: true, alcanzado: true, superado: true, current: null },
    { estado: "actual", activo: true, fuera: false, alcanzado: true, superado: false, current: "step" },
  ]);
});
