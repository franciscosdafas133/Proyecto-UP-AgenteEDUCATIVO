// @vitest-environment jsdom
// Prueba sellada de T1. La copia revisar.py y la borra al terminar. No se edita ni se sube al repositorio.
import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import Chat from "./Chat";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(window.location.search),
  usePathname: () => window.location.pathname,
}));

const ID = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f09";
const TOTAL = 4;
type Respuestas = Record<string, Record<string, string>>;
let contenedor: HTMLDivElement;
let raiz: Root;
let red: "bien" | "caida" | "otra-pantalla";
let guardado: { posicion: number; respuestas: Respuestas; version: number; entregado: boolean };
let abiertos: string[];
let fin: number;

const vista = () => ({
  id: ID, titulo: "Quiz de coma", tiempos: [10, 15, 20], restante: 600_000, finaliza: guardado.entregado ? null : fin,
  servidor: Date.now(), resultados: null, ...guardado,
  secciones: [{ titulo: "Coma", puntos: TOTAL, items: Array.from({ length: TOTAL }, (_, i) => ({
    id: `coma-0${i + 1}`, tema: "coma", formato: "eleccion", enunciado: `Consigna número ${i + 1}.`, texto: "",
    campos: [{ id: "c1", etiqueta: "Opción", opciones: ["Primera", "Segunda"] }],
  })) }],
});

const servidor = vi.fn(async (entrada: RequestInfo | URL, opciones: RequestInit = {}) => {
  const url = new URL(String(entrada), "http://localhost").pathname;
  if (red === "caida") throw new TypeError("Failed to fetch");
  if (url === "/api/historial") return Response.json({ conversaciones: [] });
  if (url !== "/api/quiz") return Response.json({});
  if (opciones.method !== "POST") {
    return Response.json({ proxima: null, intentos: [{
      id: ID, titulo: "Quiz de coma", terminado: guardado.entregado, entregado: guardado.entregado,
      actualizado: new Date().toISOString(),
    }] });
  }
  const pedido = JSON.parse(String(opciones.body));
  if (pedido.accion === "abrir") {
    abiertos.push(pedido.id);
    return Response.json(vista());
  }
  if (red === "otra-pantalla" || pedido.version !== guardado.version) {
    return Response.json({ error: "Este quiz cambió en otra pestaña. Ábrelo de nuevo." }, { status: 409 });
  }
  guardado = { ...guardado, respuestas: pedido.respuestas, posicion: pedido.posicion, version: guardado.version + 1 };
  return Response.json(vista());
});

const esperar = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
const texto = () => contenedor.textContent ?? "";
const boton = (nombre: string) => [...contenedor.querySelectorAll<HTMLElement>("button, a")]
  .find((b) => b.textContent?.trim() === nombre || b.getAttribute("aria-label") === nombre);
async function pulsar(nombre: string) {
  const b = boton(nombre);
  expect(b, `no está el botón «${nombre}»`).toBeTruthy();
  await act(async () => b!.click());
  await esperar(50);
}
async function montar() {
  raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-1" })));
  await esperar(150);
}
/** Recargar: la página se cierra y se abre otra vez, con la misma dirección y el mismo almacenamiento. */
async function recargar() {
  window.dispatchEvent(new Event("pagehide"));
  await act(async () => raiz.unmount());
  contenedor.replaceChildren();
  await montar();
}
async function elegir(opcion: string) {
  const campo = contenedor.querySelector<HTMLInputElement>(`input[type=radio][value="${opcion}"]`)
    ?? [...contenedor.querySelectorAll("label")].find((l) => l.textContent?.trim() === opcion)?.querySelector("input");
  if (campo) return act(async () => campo.click());
  const lista = contenedor.querySelector<HTMLSelectElement>(".quiz select")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(lista, opcion);
    lista.dispatchEvent(new Event("change", { bubbles: true }));
  });
}
async function hastaLaTercera() {
  window.history.replaceState(null, "", `/?quizId=${ID}`);
  await montar();
  expect(texto()).toContain(`Pregunta 1 de ${TOTAL}`);
  await pulsar("Siguiente");
  await pulsar("Siguiente");
  await elegir("Segunda");
  await esperar(600);
  expect(guardado).toMatchObject({ posicion: 2, respuestas: { "coma-03": { c1: "Segunda" } } });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", servidor);
  Element.prototype.scrollIntoView = vi.fn();
  red = "bien";
  fin = Date.now() + 600_000;
  abiertos = [];
  guardado = { posicion: 0, respuestas: {}, version: 1, entregado: false };
  contenedor = document.createElement("div");
  document.body.append(contenedor);
});
afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  sessionStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
});

it("1. al recargar vuelve a la misma pregunta con lo que respondió", async () => {
  await hastaLaTercera();
  await recargar();
  expect(texto()).toContain(`Pregunta 3 de ${TOTAL}`);
  expect(guardado.respuestas["coma-03"].c1).toBe("Segunda");
});

it("2. si salió del quiz, al recargar ve el inicio con «Tienes un quiz en curso» y «Continuar» lo devuelve a su pregunta", async () => {
  await hastaLaTercera();
  await pulsar("Volver al chat");
  expect(texto()).not.toContain(`Pregunta 3 de ${TOTAL}`);
  await recargar();
  expect(texto()).not.toContain(`Pregunta 3 de ${TOTAL}`);
  expect(texto()).toContain("Tienes un quiz en curso");
  await pulsar("Continuar");
  await esperar(100);
  expect(abiertos.at(-1)).toBe(ID);
  expect(texto()).toContain(`Pregunta 3 de ${TOTAL}`);
});

it("3. un quiz ya entregado no se anuncia como «en curso»", async () => {
  guardado.entregado = true;
  await montar();
  expect(texto()).not.toContain("Tienes un quiz en curso");
});

it("4. si otra pantalla cambió el quiz, puede abrir la versión guardada", async () => {
  await hastaLaTercera();
  red = "otra-pantalla";
  await elegir("Primera");
  await esperar(600);
  guardado = { posicion: 1, respuestas: { "coma-02": { c1: "Segunda" } }, version: 9, entregado: false };
  await pulsar("Abrir la versión guardada");
  await esperar(100);
  expect(texto()).toContain(`Pregunta 2 de ${TOTAL}`);
  red = "bien";
  await pulsar("Siguiente");
  await esperar(600);
  expect(guardado).toMatchObject({ posicion: 2, version: 10 });
});

it("5. si otra pantalla cambió el quiz, también puede salir", async () => {
  await hastaLaTercera();
  red = "otra-pantalla";
  await elegir("Primera");
  await esperar(600);
  await pulsar("Volver al chat");
  if (contenedor.querySelector("#quiz-titulo")) await pulsar("Salir sin guardar");
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
});

it("6. sin internet avisa, deja seguir y guarda al volver la conexión", async () => {
  await hastaLaTercera();
  red = "caida";
  await elegir("Primera");
  await esperar(600);
  expect(texto()).toContain("No se guardó tu última respuesta");
  await pulsar("Siguiente");
  expect(texto()).toContain(`Pregunta 4 de ${TOTAL}`);
  red = "bien";
  await vi.waitFor(async () => {
    await esperar(200);
    expect(guardado).toMatchObject({ posicion: 3, respuestas: { "coma-03": { c1: "Primera" } } });
  }, { timeout: 20_000, interval: 300 });
}, 30_000);
