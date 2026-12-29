// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { QUIZ_CAMBIADO } from "@/lib/quiz-en-curso";
import { estadoQuiz, vistaQuiz, type EstadoQuiz } from "@/lib/quiz-practico";
import Chat from "./Chat";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));

const ID = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f21";
const AVISO = "Tienes un quiz en curso";
let contenedor: HTMLDivElement;
let raiz: Root;
let estado: EstadoQuiz;
let version: number;
let dueno: string;
let cuenta: string;
let sinRed: boolean;
let pedidos: { accion: string; id: string; version?: number }[];
/** Lo que espera «abrir» antes de responder. */
let espera: Promise<void> | null;
let abrirChoca: number;
let fallaAbrir: (() => Response) | null;

/** Guarda de verdad y, como la ruta, solo muestra a cada cuenta sus quizzes. */
async function servidor(ruta: string, opciones: RequestInit = {}) {
  if (sinRed) throw new TypeError("Failed to fetch");
  if (ruta !== "/api/quiz") return Response.json({ conversaciones: [] });
  if (opciones.method !== "POST") {
    return Response.json({ proxima: null, intentos: cuenta !== dueno ? [] : [{
      id: ID, titulo: "Quiz de coma", actualizado: new Date().toISOString(),
      terminado: false, entregado: estado.entregado, sinEmpezar: estado.restante === null,
    }] });
  }
  const pedido = JSON.parse(String(opciones.body));
  pedidos.push(pedido);
  if (cuenta !== dueno) return Response.json({ error: "No encontré ese quiz." }, { status: 404 });
  if (pedido.accion === "abrir") {
    if (fallaAbrir) return fallaAbrir();
    if (abrirChoca-- > 0) return Response.json({ error: QUIZ_CAMBIADO }, { status: 409 });
    await espera;
  } else if (!estado.entregado) {
    if ("version" in pedido && pedido.version !== version) return Response.json({ error: QUIZ_CAMBIADO }, { status: 409 });
    version += 1;
    if (pedido.accion === "reloj") estado = { ...estado, restante: 600_000, finaliza: Date.now() + 600_000 };
    else estado = { ...estado, respuestas: pedido.respuestas, posicion: pedido.posicion,
      entregado: pedido.accion === "entregar", finaliza: pedido.accion === "borrador" ? estado.finaliza : null };
  }
  return Response.json(vistaQuiz(ID, "Quiz de coma", version, estado));
}

const pasar = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
const texto = () => contenedor.textContent ?? "";
const boton = (nombre: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.trim() === nombre);
const campo = () => contenedor.querySelector<HTMLInputElement>(".quiz input[type=text]")!;
async function pulsar(nombre: string) {
  expect(boton(nombre), nombre).toBeDefined();
  await act(async () => boton(nombre)!.click());
  await pasar(0);
}
const escribir = (valor: string) => act(async () => {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(campo(), valor);
  campo().dispatchEvent(new Event("input", { bubbles: true }));
});
async function entrar(usuarioId = "alumno-1", direccion = "/") {
  cuenta = usuarioId;
  window.history.replaceState(null, "", direccion);
  raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(Chat, { usuarioId })));
  await pasar(100);
}
async function irse() {
  window.dispatchEvent(new Event("pagehide"));
  await act(async () => raiz.unmount());
}
const abrirQuiz = () => entrar("alumno-1", `/?quizId=${ID}`);
async function hastaLaTercera() {
  await abrirQuiz();
  await pulsar("Siguiente");
  await pulsar("Siguiente");
  await escribir("tres");
  await pasar(500);
}
/** Otra pantalla deja el quiz en la pregunta 2, y esta intenta guardar encima. */
async function chocar() {
  await hastaLaTercera();
  version += 3;
  estado = { ...estado, posicion: 1, respuestas: { p2: { c: "otra pantalla" } } };
  await escribir("tarde");
  await pasar(500);
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", vi.fn(servidor));
  Element.prototype.scrollIntoView = vi.fn();
  const vistas = [1, 2, 3, 4].map((n) => ({
    id: `p${n}`, tema: "coma", formato: "texto", enunciado: `Pregunta número ${n}.`, texto: "",
    campos: [{ id: "c", etiqueta: "Respuesta", opciones: [] }],
  }));
  estado = estadoQuiz.parse({
    secciones: [{ titulo: "Coma", puntos: 4, items: vistas }], vistas, tiempos: [10, 15, 20], respuestas: {},
    posicion: 0, restante: 600_000, finaliza: Date.now() + 600_000, resultados: null,
  });
  version = 1;
  dueno = "alumno-1";
  sinRed = false;
  pedidos = [];
  espera = null;
  abrirChoca = 0;
  fallaAbrir = null;
  contenedor = document.body.appendChild(document.createElement("div"));
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  sessionStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it.each(["recargar", "volver en una pestaña nueva"])("al %s encuentra la misma pregunta con lo que respondió", async (caso) => {
  await hastaLaTercera();
  await irse();
  if (caso !== "recargar") sessionStorage.clear();
  await entrar();
  expect(texto()).toContain("Pregunta 3 de 4");
  expect(campo().value).toBe("tres");
});

it("si el navegador trae la página tal como estaba, lo guardado al irse no pasa por un cambio de otra pantalla", async () => {
  await hastaLaTercera();
  await escribir("tres y algo");
  await act(async () => { window.dispatchEvent(new Event("pagehide")); });
  await escribir("tres y más");
  await pasar(1_000);
  expect(estado.respuestas.p3.c).toBe("tres y más");
  expect(boton("Abrir la versión guardada")).toBeUndefined();
});

it.each(["con el reloj corriendo", "en pausa"])("al salir %s, el inicio ofrece «Continuar» y no lo abre solo", async (caso) => {
  await hastaLaTercera();
  if (caso === "en pausa") await pulsar("Pausar");
  await pulsar("Volver al chat");
  expect(texto()).toContain(AVISO);
  await irse();
  await entrar();
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
  expect(texto()).toContain(AVISO);
  await pulsar("Continuar");
  expect(texto()).toContain(caso === "en pausa" ? "Quiz en pausa" : "Pregunta 3 de 4");
  expect(pedidos.filter((p) => p.accion === "abrir").at(-1)!.id).toBe(ID);
});

it("un quiz entregado, aunque falte corregirlo, no se anuncia ni se vuelve a abrir solo", async () => {
  await hastaLaTercera();
  await pulsar("Entregar");
  await pulsar("Confirmar entrega");
  expect(texto()).toContain("Quiz entregado");
  await irse();
  await entrar();
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
  expect(texto()).not.toContain(AVISO);
});

it("un quiz sin empezar no se anuncia; al elegir el tiempo ya cuenta", async () => {
  estado = { ...estado, restante: null, finaliza: null };
  await abrirQuiz();
  await pulsar("Volver al chat");
  expect(texto()).not.toContain(AVISO);
  await irse();
  await abrirQuiz();
  await pulsar("Empezar");
  await irse();
  await entrar();
  expect(texto()).toContain("Pregunta 1 de 4");
});

it("otro alumno en la misma computadora no ve ni intenta abrir el quiz anterior", async () => {
  await hastaLaTercera();
  await irse();
  pedidos = [];
  await entrar("alumno-2");
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
  expect(texto()).not.toContain(AVISO);
  expect(pedidos).toEqual([]);
});

it("recargar una pestaña que estaba en el chat no abre el quiz de otra pestaña", async () => {
  await hastaLaTercera();
  await pulsar("Volver al chat");
  localStorage.setItem("chat-ia:quiz:alumno-1", ID);
  await irse();
  await entrar();
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
});

it("un enlace a otra actividad vale más que el quiz recordado", async () => {
  await hastaLaTercera();
  await irse();
  await entrar("alumno-1", "/?practicar=sujeto");
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
});

it("si al abrirlo la lista lo cierra a la vez por vencido, lo abre igual", async () => {
  await hastaLaTercera();
  await irse();
  abrirChoca = 1;
  await entrar();
  expect(texto()).toContain("Pregunta 3 de 4");
});

const noExiste = () => Response.json({ error: "No encontré ese quiz." }, { status: 404 });

it("un quiz recordado que ya no existe se olvida y deja al alumno en el inicio, sin error", async () => {
  await hastaLaTercera();
  await irse();
  fallaAbrir = noExiste;
  await entrar();
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
  expect(texto()).not.toContain("No encontré ese quiz.");
  await irse();
  pedidos = [];
  await entrar();
  sessionStorage.clear();
  await irse();
  await entrar();
  expect(pedidos).toEqual([]);
});

it.each<[string, () => Response]>([
  ["no hay internet", () => { throw new TypeError("Failed to fetch"); }],
  ["la sesión venció", () => Response.json({ error: "Entra con tu correo de la universidad." }, { status: 401 })],
  ["falla el servidor", () => Response.json({ error: "No pude cargar este quiz." }, { status: 502 })],
  ["el 404 no es de la ruta", () => new Response("Not Found", { status: 404 })],
])("si %s, el quiz recordado no se olvida", async (_caso, falla) => {
  await hastaLaTercera();
  await irse();
  fallaAbrir = falla;
  await entrar();
  expect(contenedor.querySelector("[role=alert]")).not.toBeNull();
  await irse();
  fallaAbrir = null;
  await entrar();
  expect(texto()).toContain("Pregunta 3 de 4");
});

it("un enlace directo a un quiz que no existe muestra su error", async () => {
  fallaAbrir = noExiste;
  await abrirQuiz();
  expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("No encontré ese quiz.");
});

/** Recarga con algo escrito cuyo guardado sigue en camino; `llegar` lo entrega al servidor. */
async function recargarEnCamino() {
  await hastaLaTercera();
  await escribir("tres y algo");
  let llegar!: () => Promise<Response>;
  vi.mocked(fetch).mockImplementationOnce((ruta, opciones) => new Promise((ok) => {
    llegar = async () => { const res = await servidor(String(ruta), opciones); ok(res); return res; };
  }));
  await irse();
  return () => llegar();
}

it.each(["antes", "después"])("lo escrito al recargar se ve y se conserva si su guardado llega %s que el de la página nueva", async (caso) => {
  const llegar = await recargarEnCamino();
  await entrar();
  expect(campo().value).toBe("tres y algo");
  if (caso === "antes") await llegar();
  await pasar(1_000);
  if (caso === "después") expect((await llegar()).status).toBe(409);
  await escribir("tres y más");
  await pasar(1_000);
  expect(estado.respuestas.p3.c).toBe("tres y más");
  expect(boton("Abrir la versión guardada")).toBeUndefined();
});

it("lo que quedó en camino al recargar no pisa lo que otra pantalla guardó", async () => {
  await recargarEnCamino();
  version += 1;
  estado = { ...estado, posicion: 1, respuestas: { p2: { c: "otra pantalla" } } };
  await entrar();
  expect(campo().value).toBe("otra pantalla");
  await pasar(1_000);
  expect(estado.respuestas).toEqual({ p2: { c: "otra pantalla" } });
});

it("si otra pantalla guarda entre abrirlo y el primer guardado, sigue ofreciendo la versión guardada", async () => {
  await recargarEnCamino();
  await entrar();
  version += 1;
  estado = { ...estado, posicion: 1, respuestas: { p2: { c: "otra pantalla" } } };
  await pasar(1_000);
  expect(boton("Abrir la versión guardada")).toBeDefined();
  expect(estado.respuestas).toEqual({ p2: { c: "otra pantalla" } });
});

it("«Abrir la versión guardada» muestra lo último guardado y desde ahí se sigue guardando", async () => {
  await chocar();
  expect(contenedor.querySelector("[role=alert]")!.textContent).toBe(QUIZ_CAMBIADO);
  await pulsar("Abrir la versión guardada");
  expect(texto()).toContain("Pregunta 2 de 4");
  expect(campo().value).toBe("otra pantalla");
  expect(boton("Abrir la versión guardada")).toBeUndefined();
  await escribir("sigo aquí");
  await pasar(500);
  expect(estado.respuestas).toEqual({ p2: { c: "sigo aquí" } });
});

it("lo escrito justo antes de abrir la versión guardada no la reemplaza", async () => {
  await chocar();
  await escribir("más tarde todavía");
  let soltar!: () => void;
  espera = new Promise((ok) => { soltar = ok; });
  await pulsar("Abrir la versión guardada");
  await pasar(500);
  await act(async () => { soltar(); await vi.advanceTimersByTimeAsync(0); });
  await pasar(1_000);
  expect(campo().value).toBe("otra pantalla");
  // Ni por un momento: lo reemplazado no llega a enviarse.
  expect(pedidos.at(-1)!.accion).toBe("abrir");
  expect(estado.respuestas).toEqual({ p2: { c: "otra pantalla" } });
});

it("si otra pantalla cambió el quiz, «Volver al chat» ofrece «Salir sin guardar» y sale", async () => {
  await chocar();
  await pulsar("Volver al chat");
  expect(boton("Guardar y salir")).toBeUndefined();
  await pulsar("Salir sin guardar");
  expect(contenedor.querySelector("#quiz-titulo")).toBeNull();
  expect(texto()).toContain(AVISO);
  expect(estado.respuestas).toEqual({ p2: { c: "otra pantalla" } });
});

it("si otra pantalla lo empezó antes, «Empezar» también ofrece la versión guardada", async () => {
  estado = { ...estado, restante: null, finaliza: null };
  await abrirQuiz();
  vi.mocked(fetch).mockResolvedValueOnce(Response.json({ error: "Ese tiempo ya se eligió o no está disponible." }, { status: 409 }));
  estado = { ...estado, restante: 600_000, finaliza: Date.now() + 600_000 };
  await pulsar("Empezar");
  await pulsar("Abrir la versión guardada");
  expect(texto()).toContain("Pregunta 1 de 4");
});

it("quedarse sin pausas no se toma por un cambio de otra pantalla", async () => {
  await abrirQuiz();
  vi.mocked(fetch).mockResolvedValueOnce(Response.json({ error: "Ya usaste las 3 pausas de este quiz." }, { status: 409 }));
  await pulsar("Pausar");
  expect(texto()).toContain("Ya usaste las 3 pausas");
  expect(boton("Abrir la versión guardada")).toBeUndefined();
});

it("sin internet avisa, deja pasar de pregunta y guarda al volver la conexión", async () => {
  await hastaLaTercera();
  sinRed = true;
  await escribir("sin red");
  await pasar(500);
  expect(texto()).toContain("No se guardó tu última respuesta");
  await pulsar("Siguiente");
  expect(texto()).toContain("Pregunta 4 de 4");
  sinRed = false;
  await pasar(30_000);
  expect(estado).toMatchObject({ posicion: 3, respuestas: { p3: { c: "sin red" } } });
});
