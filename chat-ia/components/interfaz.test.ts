// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FormularioDemo from "@/app/login/demo/formulario";
import FormularioIngreso from "@/app/login/formulario";
import { hoy } from "@/lib/calendario";
import { inicioDe } from "@/lib/inicio";
import Chat from "./Chat";
import Composer from "./Composer";
import Consentimiento from "./Consentimiento";
import { LogoUpHorizontal } from "./Marca";
import MessageBubble from "./MessageBubble";
import RespuestaQuiz from "./RespuestaQuiz";

const push = vi.fn();
const refresh = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, refresh }),
}));

const signInWithOAuth = vi.fn();
const signInWithPassword = vi.fn();
vi.mock("@/lib/supabase/client", () => ({
  createClient: () => ({
    auth: {
      signInWithOAuth,
      signInWithPassword,
    },
    from: () => ({ select: () => ({ eq: () => ({ maybeSingle: async () => ({ data: null }) }) }) }),
  }),
}));

let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

function boton(etiqueta: string) {
  const elemento = [...contenedor.querySelectorAll<HTMLButtonElement>("button")]
    .find((b) => (b.getAttribute("aria-label") ?? b.textContent?.trim()) === etiqueta);
  expect(elemento).toBeDefined();
  return elemento!;
}

function clic(etiqueta: string) {
  return act(async () => {
    const elemento = boton(etiqueta);
    elemento.focus();
    elemento.click();
  });
}

// Utilidades que esconden algo, también con prefijo («max-md:hidden»).
const ESCONDE = /^!?-?(hidden|invisible|collapse|sr-only|absolute|fixed|(opacity|scale|text)-(\[?0\D*|transparent)|(max-)?(h|w|size)-(0|px|\[0\D*)|clip-.*|-?translate-.*|(left|right|top|bottom|inset)-.*)$/;

/** Lo que esconde al elemento, a algo de adentro o a lo que lo contiene. Los dibujos (svg) no cuentan. */
function escondido(elemento: Element) {
  const nodos = [elemento, ...elemento.querySelectorAll("*")].filter((nodo) => !nodo.closest("svg"));
  for (let padre = elemento.parentElement; padre && padre !== contenedor; padre = padre.parentElement) nodos.push(padre);
  return nodos.flatMap((nodo) => [
    ...["style", "hidden", "aria-hidden", "inert"].filter((atributo) => nodo.hasAttribute(atributo)),
    // La flecha propia del navegador en <summary> sí se quita.
    ...[...nodo.classList].filter((clase) => clase !== "[&::-webkit-details-marker]:hidden"
      && ESCONDE.test(clase.replace(/^(?:(?:[^:[\]]|\[[^\]]*\])+:)+/, ""))),
  ]);
}

function tituloRegion(texto: string) {
  const region = contenedor.querySelector("#chat")!;
  const id = region.getAttribute("aria-labelledby");
  const titulo = document.getElementById(id ?? "");
  expect(titulo?.textContent).toBe(texto);
  expect(region.contains(titulo)).toBe(true);
  expect(titulo?.getAttribute("tabindex")).toBe("-1");
  expect(document.activeElement).toBe(titulo);
}

describe("Foco del chat", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ intentos: [] })));
  });

  it("enfoca el encabezado que da nombre a la región al abrir el quiz y al volver", async () => {
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    expect(document.activeElement).toBe(document.body);
    await clic("Quiz");
    tituloRegion("Quiz práctico");
    await clic("Volver al chat");
    tituloRegion("Nueva conversación");
  });

  it("enfoca el selector y el encabezado de la práctica mientras carga", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    await clic("Practicar");
    tituloRegion("¿Qué tema quieres practicar?");
    const tema = contenedor.querySelector<HTMLButtonElement>(".practica-temas button")!;
    await clic(tema.textContent!.trim());
    tituloRegion("Preparando tu práctica…");
    await clic("Volver al chat");
    tituloRegion("Nueva conversación");
  });

  it("la práctica separa los temas con la fecha que da el servidor", async () => {
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba", inicio: inicioDe("2027-02-17") })));
    await clic("Practicar");
    const adelante = [...contenedor.querySelectorAll("h3")].find((t) => t.textContent === "Más adelante")!;
    expect(adelante.nextElementSibling?.textContent).toBe("TextoCorreo electrónico formal");
  });

  it("cierra el diálogo al pasar a escritorio y enfoca un botón visible del historial", async () => {
    const escritorio = Object.assign(new EventTarget(), { matches: false });
    vi.stubGlobal("matchMedia", vi.fn(() => escritorio));
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    await clic("Abrir historial");
    expect(document.activeElement).toBe(boton("Cerrar historial"));
    expect(contenedor.querySelector("[role=dialog]")).not.toBeNull();
    await act(async () => {
      escritorio.matches = true;
      escritorio.dispatchEvent(new Event("change"));
    });
    expect(contenedor.querySelector("[role=dialog]")).toBeNull();
    expect(document.activeElement).toBe(boton("Nueva conversación"));
  });
});

describe("Inicio de la semana", () => {
  const abrir = (fecha: string) => act(async () => raiz.render(h(Chat, { usuarioId: "prueba", inicio: inicioDe(fecha) })));
  const guia = () => contenedor.querySelector<HTMLDetailsElement>("details.pluma-guia")!;
  const tituloSemana = () => [...contenedor.querySelectorAll(".ciclo-titulo, .ciclo-rango")].map((t) => t.textContent);
  const escribir = async (texto: string) => {
    const caja = contenedor.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, texto);
      caja.dispatchEvent(new Event("input", { bubbles: true }));
    });
  };
  const volverAPestana = () => act(async () => { document.dispatchEvent(new Event("visibilitychange")); });

  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ conversaciones: [], intentos: [] })));
  });

  it("muestra la clase de hoy, la próxima evaluación y la semana antes que la guía", async () => {
    await abrir("2027-01-11");
    const semana = contenedor.querySelector(".ciclo")!;
    expect(tituloSemana()).toEqual(["Semana 2 de 7", "del 11 al 17 de enero"]);
    const lineas = [...semana.querySelectorAll(":scope > h2, :scope > p")];
    expect(lineas.slice(2).map((linea) => linea.textContent)).toEqual([
      "Hoy: Grados del adjetivo · Artículo",
      "Próxima evaluación: Práctica calificada 1 · miércoles 13 de enero",
    ]);
    expect(lineas.flatMap(escondido)).toEqual([]);
    // Va primero, encima del recuadro de bienvenida y de la guía, con títulos del mismo nivel.
    expect(contenedor.querySelector(".pluma-welcome")!.firstElementChild).toBe(semana);
    expect(semana.compareDocumentPosition(guia()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect([...contenedor.querySelectorAll(".pluma-welcome :is(h1, h2, h3, h4)")].map((t) => `${t.tagName} ${t.textContent}`))
      .toEqual(["H2 Semana 2 de 7", "H2 ¿Qué quieres entender hoy?"]);
    // Los temas de la semana se leen día por día en el calendario; abrirlo no mueve el foco ni el chat.
    const scroller = contenedor.querySelector(".pluma-chat-scroll")!;
    scroller.scrollTop = 40;
    const abrirCalendario = semana.querySelector<HTMLButtonElement>(".ciclo-abrir")!;
    await act(async () => { abrirCalendario.focus(); abrirCalendario.click(); });
    expect(document.activeElement).toBe(abrirCalendario);
    expect(scroller.scrollTop).toBe(40);
    const temas: (string | null)[] = [];
    for (const dia of semana.querySelectorAll<HTMLButtonElement>(".ciclo-dias button")) {
      if (!/ 1[1-5] de enero/.test(dia.getAttribute("aria-label")!)) continue;
      await act(async () => dia.click());
      temas.push(semana.querySelector(".ciclo-detalle p")!.textContent);
    }
    expect(temas).toEqual(["Grados del adjetivo · Artículo", "Adverbio", "Práctica calificada 1", "Pronombre", "No hay clase"]);
    const css = readFileSync(resolve(__dirname, "pluma.css"), "utf8");
    expect(css).toMatch(/\.pluma-guia summary\s*\{[^}]*min-height:\s*44px;/);
  });

  it("se lee desde arriba, también al volver de una conversación larga", async () => {
    const ahora = Date.now();
    localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
      id: "c1", title: "Tildes", updatedAt: ahora, messages: [{ id: "m1", role: "user", content: "Hola", createdAt: ahora }],
    }));
    vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(1200);
    await abrir("2027-01-04");
    const scroller = contenedor.querySelector(".pluma-chat-scroll")!;
    expect(scroller.scrollTop).toBe(1200);
    await clic("Nueva conversación");
    expect(scroller.scrollTop).toBe(0);
  });

  it("las sugerencias abren el quiz y la práctica del tema", async () => {
    await abrir("2027-01-04");
    await clic("Quiz de «Párrafo y oración»↗");
    tituloRegion("Quiz práctico");
    expect(boton("Preparar quiz").disabled).toBe(false);
    await clic("Volver al chat");
    await clic("Practicar «Párrafo y oración» paso a paso↗");
    expect(fetch).toHaveBeenLastCalledWith("/api/practica", expect.objectContaining({
      body: JSON.stringify({ temaId: "estructura", accion: "abrir" }),
    }));
  });

  it("antes de las clases ofrece elegir un tema", async () => {
    await abrir("2026-12-28");
    await clic("Practicar un tema paso a paso, con preguntas guiadas↗");
    tituloRegion("¿Qué tema quieres practicar?");
  });

  it("las tres frases se abren solas una vez y se pueden reabrir", async () => {
    await abrir("2027-01-04");
    expect(guia().open).toBe(true);
    expect(guia().querySelectorAll("li")).toHaveLength(3);
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await abrir("2027-01-05");
    expect(guia().open).toBe(false);
    expect(escondido(guia())).toEqual([]);
    await act(async () => guia().querySelector("summary")!.click());
    expect(guia().open).toBe(true);
  });

  it("no marca la guía como vista hasta que aparece en pantalla", async () => {
    const instancias: {
      cb: IntersectionObserverCallback;
      observado: Element | null;
      desconectado: boolean;
    }[] = [];
    class ObservadorFalso {
      cb: IntersectionObserverCallback;
      observado: Element | null = null;
      desconectado = false;
      constructor(cb: IntersectionObserverCallback) {
        this.cb = cb;
        instancias.push(this);
      }
      observe(el: Element) { this.observado = el; }
      disconnect() { this.desconectado = true; }
      unobserve() {}
      takeRecords() { return []; }
    }
    vi.stubGlobal("IntersectionObserver", ObservadorFalso);

    await abrir("2027-01-04");
    expect(guia().open).toBe(true);
    expect(instancias).toHaveLength(1);
    expect(instancias[0].observado).toBe(guia());
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBeNull();

    // Fuera de pantalla o apenas asomando el borde: sigue sin marcarse.
    const avisar = (inst: (typeof instancias)[number], isIntersecting: boolean, intersectionRatio: number) =>
      act(async () => inst.cb([{ isIntersecting, intersectionRatio } as IntersectionObserverEntry], inst as unknown as IntersectionObserver));
    await avisar(instancias[0], false, 0);
    await avisar(instancias[0], true, 0.1);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBeNull();
    expect(instancias[0].desconectado).toBe(false);

    // Si el alumno sale sin bajar a verla, al volver sigue abierta.
    await act(async () => raiz.unmount());
    expect(instancias[0].desconectado).toBe(true);
    raiz = createRoot(contenedor);
    await abrir("2027-01-05");
    expect(guia().open).toBe(true);
    expect(instancias).toHaveLength(2);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBeNull();

    // Cuando aparece en pantalla, se marca como vista y deja de observar.
    await avisar(instancias[1], true, 0.6);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBe("1");
    expect(instancias[1].desconectado).toBe(true);

    // En la siguiente visita ya aparece cerrada.
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await abrir("2027-01-06");
    expect(guia().open).toBe(false);
    expect(instancias).toHaveLength(2);
  });

  it("no gasta la primera vez si el alumno vuelve a una conversación guardada de hoy", async () => {
    const ahora = Date.now();
    localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
      id: "c1", title: "Tildes", updatedAt: ahora, messages: [{ id: "m1", role: "user", content: "Hola", createdAt: ahora }],
    }));
    await abrir("2027-01-04");
    expect(guia()).toBeNull();
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBeNull();
    await clic("Nueva conversación");
    expect(guia().open).toBe(true);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBe("1");
  });

  it("la marca de la guía es por usuario y espera al historial del servidor", async () => {
    const ahora = Date.now();
    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));
    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-a", inicio: inicioDe("2027-01-11") })));
    // Mientras llega el historial del servidor, la guía no se marca como vista.
    expect(localStorage.getItem("eduka-guia-vista:alumno-a")).toBeNull();
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        id: "remota-hoy",
        title: "Duda de hoy",
        updatedAt: ahora,
        sesionId: "11111111-1111-4111-8111-111111111111",
        messages: [{ id: "m1", role: "user", content: "Hola hoy", createdAt: ahora }],
      }],
    })));
    // Se abrió la conversación de hoy del servidor: la guía nunca se mostró y sigue pendiente.
    expect(guia()).toBeNull();
    expect(localStorage.getItem("eduka-guia-vista:alumno-a")).toBeNull();
    await clic("Nueva conversación");
    expect(guia().open).toBe(true);
    expect(localStorage.getItem("eduka-guia-vista:alumno-a")).toBe("1");

    // Otro usuario en el mismo navegador sí ve la guía abierta.
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ conversaciones: [], intentos: [] })));
    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-b", inicio: inicioDe("2027-01-11") })));
    expect(guia().open).toBe(true);
    expect(localStorage.getItem("eduka-guia-vista:alumno-b")).toBe("1");
  });

  it("con historial local de ayer en hora de Lima abre el inicio; con uno de hoy abre la conversación", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    // 23:30 del 11/1 en Lima (ya es 12/1 en UTC).
    vi.setSystemTime(new Date("2027-01-12T04:30:00Z"));
    // 23:55 del 10/1 en Lima (ayer en Lima, aunque en UTC es 11/1).
    const ayerLima = Date.parse("2027-01-11T04:55:00Z");
    localStorage.setItem("chat-ia:conversations:prueba:vieja", JSON.stringify({
      id: "vieja", title: "Clase de ayer", updatedAt: ayerLima,
      messages: [{ id: "m1", role: "user", content: "Pregunta de ayer", createdAt: ayerLima }],
    }));

    await abrir("2027-01-11");
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    expect(document.getElementById("chat-title")?.textContent).toBe("Nueva conversación");
    // No crea conversaciones vacías guardadas y la de ayer sigue en el historial.
    const claves = Object.keys(localStorage).filter((k) => k.startsWith("chat-ia:conversations:prueba:"));
    expect(claves).toEqual(["chat-ia:conversations:prueba:vieja"]);
    await clic("Clase de ayer");
    expect(contenedor.textContent).toContain("Pregunta de ayer");

    // 00:05 del 11/1 en Lima (hoy en Lima): se abre directamente al entrar.
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    const hoyLima = Date.parse("2027-01-11T05:05:00Z");
    localStorage.setItem("chat-ia:conversations:prueba:de-hoy", JSON.stringify({
      id: "de-hoy", title: "Ejercicio en curso", updatedAt: hoyLima,
      messages: [{ id: "m2", role: "user", content: "Sigo con el artículo", createdAt: hoyLima }],
    }));
    await abrir("2027-01-11");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Sigo con el artículo");
  });

  it("con historial del servidor de ayer abre el inicio y con uno de hoy abre la conversación", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-12T04:30:00Z"));
    const ayerLima = Date.parse("2027-01-11T04:55:00Z");
    vi.stubGlobal("fetch", vi.fn(async (url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return Response.json({
          conversaciones: [{
            id: "s-ayer", title: "Duda del servidor ayer", updatedAt: ayerLima,
            sesionId: "11111111-1111-4111-8111-111111111111",
            messages: [{ id: "u1", role: "user", content: "Texto de ayer", createdAt: ayerLima }],
          }],
        });
      }
      return Response.json({ intentos: [] });
    }));

    await abrir("2027-01-11");
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    const claves = Object.keys(localStorage).filter((k) => k.startsWith("chat-ia:conversations:prueba:"));
    expect(claves).toEqual(["chat-ia:conversations:prueba:s-ayer"]);
    await clic("Duda del servidor ayer");
    expect(contenedor.textContent).toContain("Texto de ayer");

    await act(async () => raiz.unmount());
    localStorage.clear();
    raiz = createRoot(contenedor);
    const hoyLima = Date.parse("2027-01-11T15:00:00Z");
    vi.stubGlobal("fetch", vi.fn(async (url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return Response.json({
          conversaciones: [{
            id: "s-hoy", title: "Duda del servidor hoy", updatedAt: hoyLima,
            sesionId: "22222222-2222-4222-8222-222222222222",
            messages: [{ id: "u2", role: "user", content: "Texto de hoy", createdAt: hoyLima }],
          }],
        });
      }
      return Response.json({ intentos: [] });
    }));
    await abrir("2027-01-11");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Texto de hoy");
  });

  it("la llegada del historial del servidor no cambia de conversación si el alumno ya empezó a escribir o a preguntar", async () => {
    const ahora = Date.now();
    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));

    await abrir("2027-01-11");
    const caja = contenedor.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, "Mi nueva consulta");
      caja.dispatchEvent(new Event("input", { bubbles: true }));
    });

    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        id: "remota-hoy", title: "Conversación previa de hoy", updatedAt: ahora,
        sesionId: "11111111-1111-4111-8111-111111111111",
        messages: [{ id: "u1", role: "user", content: "Consulta anterior", createdAt: ahora }],
      }],
    })));
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    expect(caja.value).toBe("Mi nueva consulta");
    expect(contenedor.textContent).toContain("Conversación previa de hoy");

    // Si ya envió una pregunta antes de que llegue el historial, tampoco lo saca de su conversación.
    await act(async () => raiz.unmount());
    localStorage.clear();
    raiz = createRoot(contenedor);
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      if (String(url) === "/api/chat") return new Promise<Response>(() => {});
      return Promise.resolve(Response.json({ intentos: [] }));
    }));
    await abrir("2027-01-11");
    await clic("¿Por qué se usa el artículo «el» en «el arma»?↗");
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        id: "remota-hoy-2", title: "Otra charla de hoy", updatedAt: ahora,
        sesionId: "22222222-2222-4222-8222-222222222222",
        messages: [{ id: "u2", role: "user", content: "Pregunta previa", createdAt: ahora }],
      }],
    })));
    expect(contenedor.textContent).toContain("¿Por qué se usa el artículo «el» en «el arma»?");
    expect(contenedor.textContent).not.toContain("Pregunta previa");
    expect(contenedor.textContent).toContain("Otra charla de hoy");
  });

  it("si /api/historial tarda más de 5 s, libera la pantalla sin abortarlo y muestra lo que llega tarde", async () => {
    vi.useFakeTimers();
    const ahora = Date.now();
    let senal: AbortSignal | undefined;
    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
      if (String(url) === "/api/historial") {
        senal = init?.signal ?? undefined;
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));
    await abrir("2027-01-11");
    expect(guia().open).toBe(false);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBeNull();
    await act(async () => { vi.advanceTimersByTime(5000); });
    expect(senal?.aborted).toBe(false);
    expect(guia().open).toBe(true);
    expect(localStorage.getItem("eduka-guia-vista:prueba")).toBe("1");

    // Llega tarde sin que el alumno haya interactuado: aparece la lista y se abre su charla de hoy.
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        id: "tardia-hoy", title: "Charla que llegó tarde", updatedAt: ahora,
        sesionId: "11111111-1111-4111-8111-111111111111",
        messages: [{ id: "u1", role: "user", content: "Mensaje tardío de hoy", createdAt: ahora }],
      }],
    })));
    expect(contenedor.textContent).toContain("Charla que llegó tarde");
    expect(contenedor.textContent).toContain("Mensaje tardío de hoy");

    // Si tras los 5 s el alumno ya empezó a escribir, la lista aparece igual pero no le cambia la charla.
    await act(async () => raiz.unmount());
    localStorage.clear();
    raiz = createRoot(contenedor);
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
      if (String(url) === "/api/historial") {
        senal = init?.signal ?? undefined;
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));
    await abrir("2027-01-11");
    await act(async () => { vi.advanceTimersByTime(5000); });
    expect(senal?.aborted).toBe(false);
    await escribir("Ya empecé a escribir");
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        id: "tardia-hoy-2", title: "Otra charla tardía", updatedAt: ahora,
        sesionId: "22222222-2222-4222-8222-222222222222",
        messages: [{ id: "u2", role: "user", content: "No debe reemplazar el borrador", createdAt: ahora }],
      }],
    })));
    expect(contenedor.textContent).toContain("Otra charla tardía");
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("Ya empecé a escribir");
    expect(contenedor.textContent).not.toContain("No debe reemplazar el borrador");
  });

  it("un historial tardío no borra un mensaje enviado en esa misma charla, pero sí actualiza las demás", async () => {
    vi.useFakeTimers();
    const ahora = Date.now();
    const S1 = "11111111-1111-4111-8111-111111111111";
    const S2 = "22222222-2222-4222-8222-222222222222";
    localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
      id: "c1", title: "Charla activa", updatedAt: ahora, sesionId: S1,
      messages: [
        { id: "u1", role: "user", content: "Pregunta 1", createdAt: ahora - 2000 },
        { id: "a1", role: "assistant", content: "Respuesta 1", createdAt: ahora - 1000 },
      ],
    }));
    localStorage.setItem("chat-ia:conversations:prueba:c2", JSON.stringify({
      id: "c2", title: "Otra charla", updatedAt: ahora - 5000, sesionId: S2,
      messages: [
        { id: "u2", role: "user", content: "Otra duda", createdAt: ahora - 6000 },
        { id: "a2", role: "assistant", content: "Otra respuesta", createdAt: ahora - 5000 },
      ],
    }));

    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      if (String(url) === "/api/chat") {
        const enc = new TextEncoder();
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            controller.enqueue(enc.encode('{"tipo":"trozo","texto":"Respuesta recién llegada"}\n{"tipo":"fin","estado":"ok","persistencia":"guardada"}\n'));
            controller.close();
          },
        });
        return Promise.resolve(new Response(body, { headers: { "Content-Type": "application/x-ndjson; charset=utf-8" } }));
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));

    await abrir("2027-01-11");
    await act(async () => { vi.advanceTimersByTime(6000); });
    await escribir("Mi pregunta nueva");
    await clic("Enviar");
    expect(contenedor.textContent).toContain("Mi pregunta nueva");
    expect(contenedor.textContent).toContain("Respuesta recién llegada");

    // Llega el historial con 6 mensajes en S1 (más que los 4 locales) y 4 en S2.
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [
        {
          id: S1, title: "Charla activa", updatedAt: ahora - 500, sesionId: S1,
          messages: [
            { id: "su1", role: "user", content: "Pregunta 1", createdAt: ahora - 6000 },
            { id: "sa1", role: "assistant", content: "Respuesta 1", createdAt: ahora - 5000 },
            { id: "su2", role: "user", content: "Pregunta vieja 2", createdAt: ahora - 4000 },
            { id: "sa2", role: "assistant", content: "Respuesta vieja 2", createdAt: ahora - 3000 },
            { id: "su3", role: "user", content: "Pregunta vieja 3", createdAt: ahora - 2000 },
            { id: "sa3", role: "assistant", content: "Respuesta vieja 3", createdAt: ahora - 1000 },
          ],
        },
        {
          id: S2, title: "Otra charla", updatedAt: ahora - 500, sesionId: S2,
          messages: [
            { id: "tu1", role: "user", content: "Otra duda", createdAt: ahora - 6000 },
            { id: "ta1", role: "assistant", content: "Otra respuesta", createdAt: ahora - 5000 },
            { id: "tu2", role: "user", content: "Seguimiento remoto", createdAt: ahora - 2000 },
            { id: "ta2", role: "assistant", content: "Actualización remota de otra charla", createdAt: ahora - 1000 },
          ],
        },
      ],
    })));

    expect(contenedor.textContent).toContain("Mi pregunta nueva");
    expect(contenedor.textContent).toContain("Respuesta recién llegada");
    expect(contenedor.textContent).not.toContain("Pregunta vieja 3");
    const guardadaC1 = localStorage.getItem("chat-ia:conversations:prueba:c1") ?? "";
    expect(guardadaC1).toContain("Mi pregunta nueva");
    expect(guardadaC1).toContain("Respuesta recién llegada");

    const guardadaC2 = localStorage.getItem("chat-ia:conversations:prueba:c2") ?? "";
    expect(guardadaC2).toContain("Actualización remota de otra charla");
    await clic("Otra charla");
    expect(contenedor.textContent).toContain("Actualización remota de otra charla");
  });

  it("un historial tardío no pisa una respuesta regenerada y sí actualiza las demás charlas", async () => {
    vi.useFakeTimers();
    const ahora = Date.now();
    const S1 = "11111111-1111-4111-8111-111111111111";
    const S2 = "22222222-2222-4222-8222-222222222222";
    localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
      id: "c1", title: "Diptongo", updatedAt: ahora, sesionId: S1,
      messages: [
        { id: "u1", role: "user", content: "¿Qué es un diptongo?", createdAt: ahora - 2000 },
        { id: "a1", role: "assistant", content: "Respuesta vieja del servidor", createdAt: ahora - 1000 },
      ],
    }));

    let resolverHistorial!: (res: Response) => void;
    let emitir!: (trozo: string) => void;
    let cerrarStream!: () => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      if (String(url) === "/api/chat") {
        const enc = new TextEncoder();
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            emitir = (trozo) => controller.enqueue(enc.encode(trozo));
            cerrarStream = () => controller.close();
          },
        });
        return Promise.resolve(new Response(body, { headers: { "Content-Type": "application/x-ndjson; charset=utf-8" } }));
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));

    await abrir("2027-01-11");
    await act(async () => { vi.advanceTimersByTime(6000); });
    await clic("Regenerar respuesta");

    // Mientras la regeneración está en curso, llega el historial con la respuesta vieja en S1 y otra charla S2.
    await act(async () => resolverHistorial(Response.json({
      conversaciones: [
        {
          id: S1, title: "Diptongo", updatedAt: ahora, sesionId: S1,
          messages: [
            { id: "su1", role: "user", content: "¿Qué es un diptongo?", createdAt: ahora - 2000 },
            { id: "sa1", role: "assistant", content: "Respuesta vieja del servidor", createdAt: ahora - 1000 },
          ],
        },
        {
          id: S2, title: "Charla de otro equipo", updatedAt: ahora - 500, sesionId: S2,
          messages: [
            { id: "tu1", role: "user", content: "Duda en otro equipo", createdAt: ahora - 1500 },
            { id: "ta1", role: "assistant", content: "Respuesta en otro equipo", createdAt: ahora - 500 },
          ],
        },
      ],
    })));

    await act(async () => {
      emitir('{"tipo":"trozo","texto":"Respuesta regenerada nueva"}\n{"tipo":"fin","estado":"ok","persistencia":"guardada"}\n');
      cerrarStream();
    });

    expect(contenedor.textContent).toContain("Respuesta regenerada nueva");
    expect(contenedor.textContent).not.toContain("Respuesta vieja del servidor");
    const guardadaC1 = localStorage.getItem("chat-ia:conversations:prueba:c1") ?? "";
    expect(guardadaC1).toContain("Respuesta regenerada nueva");
    expect(guardadaC1).not.toContain("Respuesta vieja del servidor");
    expect(contenedor.textContent).toContain("Charla de otro equipo");
    expect(localStorage.getItem(`chat-ia:conversations:prueba:${S2}`)).toContain("Respuesta en otro equipo");
  });

  it.each([
    "quiz",
    "práctica",
    "foto",
    "adjunto",
    "Nueva conversación",
  ] as const)("no cambia de conversación cuando llega el historial tras abrir %s", async (accion) => {
    const ahora = Date.now();
    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));
    if (accion === "foto") window.history.replaceState(null, "", "/?foto");
    try {
      await abrir("2027-01-11");
      if (accion === "quiz") await clic("Quiz");
      else if (accion === "práctica") await clic("Practicar");
      else if (accion === "adjunto") await clic("Adjuntar archivo");
      else if (accion === "Nueva conversación") await clic("Nueva conversación");

      await act(async () => resolverHistorial(Response.json({
        conversaciones: [{
          id: "remota-hoy", title: "Charla remota de hoy", updatedAt: ahora,
          sesionId: "11111111-1111-4111-8111-111111111111",
          messages: [{ id: "u1", role: "user", content: "Mensaje remoto de hoy", createdAt: ahora }],
        }],
      })));

      if (accion === "quiz" || accion === "práctica") {
        expect(contenedor.textContent).not.toContain("Mensaje remoto de hoy");
        await clic("Volver al chat");
      }
      expect(contenedor.querySelector(".ciclo")).not.toBeNull();
      expect(contenedor.textContent).not.toContain("Mensaje remoto de hoy");
      expect(contenedor.textContent).toContain("Charla remota de hoy");
    } finally {
      window.history.replaceState(null, "", "/");
    }
  });

  it.each([
    "texto",
    "adjunto",
    "respuesta en curso",
    "práctica",
    "quiz",
    "sin red",
  ] as const)("al cambiar de día en Lima no refresca con %s y lo intenta después al quedar el inicio limpio", async (bloqueo) => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-22T15:00:00Z"));
    refresh.mockClear();

    let emitir!: (trozo: string) => void;
    let cerrarStream!: () => void;
    let abortado = false;
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
      if (String(url) === "/api/historial") return Promise.resolve(Response.json({ conversaciones: [] }));
      if (String(url) === "/api/chat") {
        init?.signal?.addEventListener("abort", () => { abortado = true; });
        const enc = new TextEncoder();
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            emitir = (trozo) => controller.enqueue(enc.encode(trozo));
            cerrarStream = () => controller.close();
          },
        });
        return Promise.resolve(new Response(body, { headers: { "Content-Type": "application/x-ndjson; charset=utf-8" } }));
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));

    await abrir("2027-01-22");
    let online = true;
    vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);

    if (bloqueo === "texto") {
      await escribir("Borrador sin enviar");
    } else if (bloqueo === "adjunto") {
      const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
      const archivo = new File(["hola"], "texto.txt", { type: "text/plain" });
      await act(async () => {
        Object.defineProperty(input, "files", { value: [archivo], configurable: true });
        input.dispatchEvent(new Event("change", { bubbles: true }));
      });
    } else if (bloqueo === "respuesta en curso") {
      await escribir("Pregunta en curso");
      await clic("Enviar");
    } else if (bloqueo === "práctica") {
      await clic("Practicar");
    } else if (bloqueo === "quiz") {
      await clic("Quiz");
    } else if (bloqueo === "sin red") {
      online = false;
    }

    // Ya es 23/1 en Lima (00:05): con el bloqueo activo no debe refrescar.
    vi.setSystemTime(new Date("2027-01-23T05:05:00Z"));
    await volverAPestana();
    expect(refresh).not.toHaveBeenCalled();
    expect(abortado).toBe(false);

    // Al liberar el bloqueo y volver con el inicio limpio, sí refresca (el día no quedó dado por actualizado).
    if (bloqueo === "texto") {
      await escribir("");
      await volverAPestana();
    } else if (bloqueo === "adjunto") {
      await clic("Quitar adjunto");
      await volverAPestana();
    } else if (bloqueo === "respuesta en curso") {
      await act(async () => {
        emitir('{"tipo":"trozo","texto":"Respuesta completa"}\n{"tipo":"fin","estado":"ok","persistencia":"guardada"}\n');
        cerrarStream();
      });
      // En una conversación reciente tampoco refresca hasta volver al inicio.
      await volverAPestana();
      expect(refresh).not.toHaveBeenCalled();
      await clic("Nueva conversación");
    } else if (bloqueo === "práctica" || bloqueo === "quiz") {
      await clic("Volver al chat");
    } else if (bloqueo === "sin red") {
      online = true;
      await volverAPestana();
    }

    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("compara con la fecha del servidor: no refresca antes de medianoche en Lima y reintenta con reloj adelantado", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-23T04:55:00Z")); // 23:55 del 22/1 en Lima
    refresh.mockClear();

    await abrir("2027-01-22");
    await volverAPestana();
    expect(refresh).not.toHaveBeenCalled();

    // Reloj del equipo adelantado al 23/1 en Lima mientras el servidor sigue devolviendo 22/1.
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    vi.setSystemTime(new Date("2027-01-23T05:05:00Z"));
    await abrir("2027-01-22");
    await volverAPestana();
    expect(refresh).toHaveBeenCalledTimes(1);

    // El servidor siguió devolviendo 22/1: al volver otra vez, reintenta.
    await abrir("2027-01-22");
    await volverAPestana();
    expect(refresh).toHaveBeenCalledTimes(2);

    // Cuando el servidor ya devuelve 23/1, deja de refrescar.
    await abrir("2027-01-23");
    await volverAPestana();
    expect(refresh).toHaveBeenCalledTimes(2);
  });

  it("si la pestaña quedó en una conversación de ayer, al volver otro día muestra el inicio y conserva la conversación", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-22T15:00:00Z"));
    refresh.mockClear();
    const ayer = Date.parse("2027-01-22T14:00:00Z");
    localStorage.setItem("chat-ia:conversations:prueba:c-ayer", JSON.stringify({
      id: "c-ayer", title: "Charla de ayer", updatedAt: ayer,
      messages: [{ id: "m1", role: "user", content: "Duda del 22", createdAt: ayer }],
    }));

    await abrir("2027-01-22");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Duda del 22");

    // Al cambiar de día con borrador sin enviar, no abandona la conversación ni refresca.
    await escribir("Sigo escribiendo");
    vi.setSystemTime(new Date("2027-01-23T15:00:00Z"));
    await volverAPestana();
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Duda del 22");
    expect(refresh).not.toHaveBeenCalled();

    // Al vaciar el borrador y volver a la pestaña, muestra el inicio y refresca; la charla sigue en el historial.
    await escribir("");
    await volverAPestana();
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    expect(document.getElementById("chat-title")?.textContent).toBe("Nueva conversación");
    expect(refresh).toHaveBeenCalledTimes(1);

    // Si el alumno abre manualmente la charla de ayer en el mismo día (23/1), volver a la pestaña no lo saca.
    await abrir("2027-01-23");
    await clic("Charla de ayer");
    expect(contenedor.textContent).toContain("Duda del 22");
    await volverAPestana();
    expect(contenedor.textContent).toContain("Duda del 22");
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("pasar la medianoche no saca de una charla activa hasta cumplir 4 horas sin actividad", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    // Último mensaje a las 23:58 del 22/1 en Lima (con adjunto enviado en la charla).
    const antesMedianoche = Date.parse("2027-01-23T04:58:00Z");
    vi.setSystemTime(new Date(antesMedianoche));
    refresh.mockClear();
    localStorage.setItem("chat-ia:conversations:prueba:noche", JSON.stringify({
      id: "noche",
      title: "Duda nocturna",
      updatedAt: antesMedianoche,
      messages: [{
        id: "m1",
        role: "user",
        content: "Revisa mi párrafo adjunto",
        createdAt: antesMedianoche,
        adjunto: { nombre: "borrador.pdf", tipo: "pdf", tamano: 2048 },
      }],
    }));

    await abrir("2027-01-22");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("borrador.pdf");

    // Vuelve a las 00:02 del 23/1 (4 minutos después, sin borrador pendiente): sigue en su charla con el adjunto.
    vi.setSystemTime(new Date("2027-01-23T05:02:00Z"));
    await volverAPestana();
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Revisa mi párrafo adjunto");
    expect(contenedor.textContent).toContain("borrador.pdf");
    expect(refresh).not.toHaveBeenCalled();

    // A las 04:00 del 23/1 (4 horas y 2 minutos después): ahora sí vuelve al inicio y refresca.
    vi.setSystemTime(new Date("2027-01-23T09:00:00Z"));
    await volverAPestana();
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("recargar pasada la medianoche conserva la charla activa hasta cumplir 4 horas sin actividad", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    const antesMedianoche = Date.parse("2027-01-23T04:58:00Z"); // 23:58 del 22/1 en Lima
    const sesion = "11111111-1111-4111-8111-111111111111";
    localStorage.setItem("chat-ia:conversations:prueba:noche", JSON.stringify({
      id: "noche", title: "Duda nocturna", updatedAt: antesMedianoche, sesionId: sesion,
      messages: [{ id: "m1", role: "user", content: "Sigo estudiando tarde", createdAt: antesMedianoche }],
    }));

    // Recarga a las 00:02 del 23/1 (4 min después): sigue en la charla activa.
    vi.setSystemTime(new Date("2027-01-23T05:02:00Z"));
    await abrir("2027-01-23");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Sigo estudiando tarde");

    // También al recargar en otro navegador desde /api/historial dentro de las 4 horas.
    await act(async () => raiz.unmount());
    localStorage.clear();
    raiz = createRoot(contenedor);
    vi.stubGlobal("fetch", vi.fn(async (url: RequestInfo | URL) => {
      if (String(url) === "/api/historial") {
        return Response.json({
          conversaciones: [{
            id: sesion, title: "Duda nocturna", updatedAt: antesMedianoche, sesionId: sesion,
            messages: [{ id: "m1", role: "user", content: "Sigo estudiando tarde", createdAt: antesMedianoche }],
          }],
        });
      }
      return Response.json({ intentos: [] });
    }));
    await abrir("2027-01-23");
    expect(contenedor.querySelector(".ciclo")).toBeNull();
    expect(contenedor.textContent).toContain("Sigo estudiando tarde");

    // A las 04:00 del 23/1 (4 horas y 2 minutos después): ahora sí abre el inicio.
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    vi.setSystemTime(new Date("2027-01-23T09:00:00Z"));
    await abrir("2027-01-23");
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
  });

  it("entrar por /?pedir=…, abrir el quiz sin enviar y volver otro día no refresca con el borrador puesto", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-17T15:00:00Z"));
    refresh.mockClear();
    window.history.replaceState(null, "", "/?pedir=Practica%20tildes");
    try {
      await abrir("2027-01-17");
      expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("Practica tildes");
      await clic("Quiz");
      vi.setSystemTime(new Date("2027-01-18T15:00:00Z"));
      await clic("Volver al chat");
      expect(refresh).not.toHaveBeenCalled();
      expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("Practica tildes");

      // Si luego vacía el borrador y vuelve a la pestaña, sí refresca.
      await escribir("");
      await volverAPestana();
      expect(refresh).toHaveBeenCalledTimes(1);
    } finally {
      window.history.replaceState(null, "", "/");
    }
  });

  it.each([["solo", false], ["con un archivo", true]])("el pedido de /?pedir=… ya enviado %s no reaparece escrito al volver del quiz", async (_, conArchivo) => {
    window.history.replaceState(null, "", "/?pedir=Practica%20tildes");
    try {
      await abrir("2027-01-17");
      if (conArchivo) {
        const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
        Object.defineProperty(input, "files", { value: [new File(["hola"], "nota.txt", { type: "text/plain" })], configurable: true });
        await act(async () => { input.dispatchEvent(new Event("change", { bubbles: true })); });
      }
      await clic("Enviar");
      await vi.waitFor(() => expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe(""));
      await clic("Quiz");
      await clic("Volver al chat");
      expect(contenedor.textContent).toContain("Practica tildes");
      expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("");
    } finally {
      window.history.replaceState(null, "", "/");
    }
  });

  it("«Nueva conversación» tras la medianoche con una respuesta en curso refresca el inicio al detenerse", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2027-01-17T15:00:00Z"));
    refresh.mockReset();
    refresh.mockImplementation(() => {
      raiz.render(h(Chat, { usuarioId: "prueba", inicio: inicioDe(hoy()) }));
    });
    vi.stubGlobal("fetch", vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
      if (String(url) === "/api/historial") return Promise.resolve(Response.json({ conversaciones: [] }));
      if (String(url) === "/api/chat") {
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            init?.signal?.addEventListener("abort", () => {
              controller.error(Object.assign(new Error("Aborted"), { name: "AbortError" }));
            });
          },
        });
        return Promise.resolve(new Response(body, { headers: { "Content-Type": "application/x-ndjson; charset=utf-8" } }));
      }
      return Promise.resolve(Response.json({ intentos: [] }));
    }));

    try {
      await abrir("2027-01-17");
      await escribir("Pregunta antes de medianoche");
      await clic("Enviar");
      expect(boton("Detener")).toBeDefined();

      vi.setSystemTime(new Date("2027-01-18T15:00:00Z"));
      await clic("Nueva conversación");

      expect(refresh).toHaveBeenCalledTimes(1);
      expect(tituloSemana()).toEqual(["Semana 3 de 7", "del 18 al 24 de enero"]);
    } finally {
      refresh.mockReset();
    }
  });

  it.each(["práctica", "quiz", "nueva conversación"] as const)(
    "al volver al inicio al día siguiente desde %s refresca sin necesitar otro visibilitychange",
    async (origen) => {
      vi.useFakeTimers({ toFake: ["Date"] });
      // Domingo 17/1 en Lima (último día de la semana 2).
      vi.setSystemTime(new Date("2027-01-17T15:00:00Z"));
      refresh.mockReset();
      refresh.mockImplementation(() => {
        raiz.render(h(Chat, { usuarioId: "prueba", inicio: inicioDe(hoy()) }));
      });

      try {
        if (origen === "nueva conversación") {
          const domingo = Date.parse("2027-01-17T14:30:00Z");
          localStorage.setItem("chat-ia:conversations:prueba:domingo", JSON.stringify({
            id: "domingo", title: "Charla del domingo", updatedAt: domingo,
            messages: [{ id: "m1", role: "user", content: "Consulta del domingo", createdAt: domingo }],
          }));
        }

        await abrir("2027-01-17");
        if (origen === "práctica") {
          expect(tituloSemana()).toEqual(["Semana 2 de 7", "del 11 al 17 de enero"]);
          await clic("Practicar");
        } else if (origen === "quiz") {
          expect(tituloSemana()).toEqual(["Semana 2 de 7", "del 11 al 17 de enero"]);
          await clic("Quiz");
        } else {
          expect(contenedor.textContent).toContain("Consulta del domingo");
        }

        // Lunes 18/1 en Lima (semana 3): cierra sin disparar otro visibilitychange después.
        vi.setSystemTime(new Date("2027-01-18T15:00:00Z"));
        if (origen === "nueva conversación") await clic("Nueva conversación");
        else await clic("Volver al chat");

        expect(refresh).toHaveBeenCalledTimes(1);
        expect(tituloSemana()).toEqual(["Semana 3 de 7", "del 18 al 24 de enero"]);
      } finally {
        refresh.mockReset();
      }
    },
  );

  it("actualiza el inicio al llegar datos nuevos sin borrar el borrador", async () => {
    await abrir("2027-01-11");
    expect(tituloSemana()).toEqual(["Semana 2 de 7", "del 11 al 17 de enero"]);
    await escribir("Borrador sin enviar");
    await abrir("2027-01-18");
    expect(tituloSemana()).toEqual(["Semana 3 de 7", "del 18 al 24 de enero"]);
    expect(contenedor.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("Borrador sin enviar");
  });

  it("funciona aunque el navegador no deje guardar", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("bloqueado"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("bloqueado"); });
    await abrir("2027-01-04");
    expect(guia().open).toBe(true);
    expect(contenedor.querySelector(".ciclo")).not.toBeNull();
  });
});

describe("Tecla Enter al escribir", () => {
  async function pulsar(tactil: boolean, tecla: KeyboardEventInit = {}) {
    vi.stubGlobal("matchMedia", (consulta: string) => ({ matches: tactil && consulta === "(pointer: coarse)" }));
    const onSend = vi.fn();
    await act(async () => raiz.render(h(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));
    const caja = contenedor.querySelector("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, "Mi párrafo");
      caja.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const enter = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...tecla });
    await act(async () => { caja.dispatchEvent(enter); });
    return { onSend, bajaDeLinea: !enter.defaultPrevented };
  }

  it("en la computadora envía; con Mayús o al componer un acento, no", async () => {
    const { onSend, bajaDeLinea } = await pulsar(false);
    expect(onSend).toHaveBeenCalledExactlyOnceWith("Mi párrafo");
    expect(bajaDeLinea).toBe(false);
    for (const tecla of [{ shiftKey: true }, { isComposing: true }]) {
      const otra = await pulsar(false, tecla);
      expect(otra.onSend).not.toHaveBeenCalled();
      expect(otra.bajaDeLinea).toBe(true);
    }
  });

  it("en pantalla táctil baja de línea y se envía con el botón", async () => {
    const { onSend, bajaDeLinea } = await pulsar(true);
    expect(onSend).not.toHaveBeenCalled();
    expect(bajaDeLinea).toBe(true);
    await clic("Enviar");
    expect(onSend).toHaveBeenCalledExactlyOnceWith("Mi párrafo");
  });

  it("usa textos cortos en la caja de escribir sin y con adjunto, conservando la etiqueta de adjuntar", async () => {
    await act(async () => raiz.render(h(Composer, { onSend: vi.fn(), onStop: vi.fn(), isStreaming: false, visible: true })));
    const caja = contenedor.querySelector("textarea")!;
    expect(caja.placeholder).toBe("Escribe tu mensaje…");
    expect(boton("Adjuntar archivo").getAttribute("aria-label")).toBe("Adjuntar archivo");

    const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
    const archivo = new File(["hola"], "nota.txt", { type: "text/plain" });
    await act(async () => {
      Object.defineProperty(input, "files", { value: [archivo], configurable: true });
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(caja.placeholder).toBe("Tu pregunta (opcional)");

    const practicaCss = readFileSync(resolve(__dirname, "practica.css"), "utf8");
    expect(practicaCss).toMatch(/\.practica-tarjeta textarea\s*\{[^}]*min-height:\s*5\.5rem;/);
    expect(practicaCss).not.toMatch(/^\.practica-tarjeta\s*>\s*textarea\s*\{/m);
    expect(practicaCss).toMatch(/@media\s*\(max-width:\s*640px\),\s*\(pointer:\s*coarse\)\s*\{[\s\S]*?\.practica-tarjeta\s*>\s*textarea\s*\{[^}]*min-height:\s*6rem;[^}]*field-sizing:\s*content;/);
  });
});

describe("Ingreso con Google", () => {
  beforeEach(async () => {
    signInWithOAuth.mockReset();
    signInWithOAuth.mockResolvedValue({ error: null });
    await act(async () => raiz.render(h(FormularioIngreso)));
  });

  it("pide a Google la cuenta y vuelve al callback del mismo origen", async () => {
    await clic("Entrar con Google");
    expect(signInWithOAuth).toHaveBeenCalledOnce();
    expect(signInWithOAuth).toHaveBeenCalledWith({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
        queryParams: { prompt: "select_account" },
      },
    });
  });
});

it("el enlace de /login a los términos se ve", async () => {
  await act(async () => raiz.render(h(FormularioIngreso)));
  expect(escondido(contenedor.querySelector('a[href="/privacidad"]')!)).toEqual([]);
});

it("la cuenta de demostración vuelve a la página que pidió", async () => {
  signInWithPassword.mockResolvedValue({ data: { user: { id: "u1" } }, error: null });
  await act(async () => raiz.render(h(FormularioDemo, { destino: "/prueba" })));
  for (const [id, valor] of [["correo", "prueba@alum.up.edu.pe"], ["clave", "12345678"]]) {
    const campo = contenedor.querySelector<HTMLInputElement>(`#${id}`)!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(campo, valor);
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }
  await clic("Entrar");
  expect(push).toHaveBeenCalledExactlyOnceWith("/prueba");
});

describe("Aviso antes de empezar", () => {
  it("el desplegable, los términos y «Aceptar» se ven: nada los esconde", async () => {
    await act(async () => raiz.render(h(Consentimiento)));
    expect(escondido(contenedor.querySelector("details")!)).toEqual([]);
    expect(escondido(boton("Aceptar"))).toEqual([]);
  });

  it("si la cuenta no tiene perfil, muestra el motivo y «Salir» borra la copia del navegador", async () => {
    const motivo = "Tu cuenta no tiene perfil en EDÜKA.";
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ error: motivo }, { status: 409 })));
    localStorage.setItem("chat-ia:u1:c1", "{}");
    localStorage.setItem("tema", "oscuro");
    await act(async () => raiz.render(h(Consentimiento)));
    const salidasALaVista = () => [...contenedor.querySelectorAll("button")]
      .filter((b) => b.textContent === "Salir" && !b.closest("details"));
    expect(salidasALaVista()).toHaveLength(0);
    await clic("Aceptar");
    expect(contenedor.querySelector('[role="alert"]')?.textContent).toBe(motivo);

    // jsdom no navega: basta con ver a dónde iría el formulario.
    const enviado = vi.fn((evento: Event) => evento.preventDefault());
    contenedor.addEventListener("submit", enviado);
    const [salir] = salidasALaVista();
    await act(async () => salir.click());
    expect(enviado).toHaveBeenCalledOnce();
    expect((enviado.mock.calls[0][0].target as HTMLFormElement).getAttribute("action")).toBe("/auth/salir");
    expect(Object.keys(localStorage)).toEqual(["tema"]);
  });

  it("«Salir», al final del desplegable, también borra la copia del navegador", async () => {
    localStorage.setItem("chat-ia:u1:c1", "{}");
    await act(async () => raiz.render(h(Consentimiento)));
    contenedor.addEventListener("submit", (evento) => evento.preventDefault());
    expect(boton("Salir").closest("details")).not.toBeNull();
    await clic("Salir");
    expect(Object.keys(localStorage)).toEqual([]);
  });

  it("mientras guarda, el botón lo dice y no se puede pulsar otra vez", async () => {
    let responder!: (respuesta: Response) => void;
    const enviar = vi.fn(() => new Promise<Response>((resolver) => { responder = resolver; }));
    vi.stubGlobal("fetch", enviar);
    refresh.mockClear();
    await act(async () => raiz.render(h(Consentimiento)));
    await clic("Aceptar");
    expect(refresh).not.toHaveBeenCalled();
    expect(boton("Guardando…").disabled).toBe(true);
    await act(async () => responder(Response.json({ ok: true })));
    expect(enviar).toHaveBeenCalledExactlyOnceWith("/api/consentimiento", { method: "POST" });
    expect(refresh).toHaveBeenCalledOnce();
    expect(contenedor.querySelector('[role="alert"]')).toBeNull();
  });
});

describe("Reenvío de la confirmación", () => {
  beforeEach(async () => {
    vi.stubEnv("NEXT_PUBLIC_CONFIRMAR_CORREO", "1");
    await act(async () => raiz.render(h(FormularioDemo, { destino: "/" })));
    const correo = contenedor.querySelector<HTMLInputElement>("#correo")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(correo, "prueba@alum.up.edu.pe");
      correo.dispatchEvent(new Event("input", { bubbles: true }));
    });
  });

  it("reenvía con solo el correo y devuelve un aviso genérico", async () => {
    const enviar = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", enviar);
    expect(contenedor.querySelector<HTMLInputElement>("#clave")!.value).toBe("");
    await clic("Reenviar confirmación");
    expect(enviar).toHaveBeenCalledOnce();
    expect(enviar).toHaveBeenCalledWith("/api/auth/reenviar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "prueba@alum.up.edu.pe" }),
    });
    expect(contenedor.querySelector("[role=status]")?.textContent)
      .toBe("Si la cuenta existe, reenviamos el correo de confirmación.");
  });

  it("distingue el 409 del 500 y maneja el fallo de red sin exponer el cuerpo del proveedor", async () => {
    const enviar = vi.fn()
      .mockResolvedValueOnce(new Response("Detalle privado", { status: 409 }))
      .mockResolvedValueOnce(new Response("Detalle privado", { status: 500 }))
      .mockRejectedValueOnce(new Error("Sin red"));
    vi.stubGlobal("fetch", enviar);
    await clic("Reenviar confirmación");
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe("La confirmación de correo no está activa.");
    await clic("Reenviar confirmación");
    const temporal = "No se pudo reenviar la confirmación. Intenta de nuevo en unos minutos.";
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe(temporal);
    await clic("Reenviar confirmación");
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe(temporal);
    expect(boton("Reenviar confirmación").disabled).toBe(false);
  });
});

it("muestra ¿Te sirvió? con Sí/No visibles, aria-pressed y estado de valoración", async () => {
  const onValorar = vi.fn();
  const turno = "11111111-1111-4111-8111-111111111111";
  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0 },
      turnoValorable: turno,
      onValorar,
    }),
  ));
  const barra = contenedor.querySelector("[data-acciones-respuesta]");
  expect(barra?.className).not.toMatch(/opacity-0/);
  expect(barra?.textContent).toContain("¿Te sirvió?");
  expect(boton("Sí, me sirvió").textContent?.trim()).toBe("Sí");
  expect(boton("No me sirvió").textContent?.trim()).toBe("No");
  expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("false");
  await clic("Sí, me sirvió");
  expect(onValorar).toHaveBeenCalledWith("respuesta", turno, 1);

  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0, valoracion: 1 },
      turnoValorable: turno,
      onValorar,
      estadoValoracion: { tipo: "guardada", texto: "Gracias por tu valoración" },
    }),
  ));
  expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("true");
  expect(contenedor.querySelector("[data-estado-valoracion=guardada]")?.textContent).toBe("Gracias por tu valoración");

  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0 },
      turnoValorable: turno,
      onValorar,
      estadoValoracion: { tipo: "error", texto: "No se pudo guardar tu valoración. Intenta de nuevo." },
    }),
  ));
  const avisoError = contenedor.querySelector("[data-estado-valoracion=error]");
  expect(avisoError?.textContent).toBe("No se pudo guardar tu valoración. Intenta de nuevo.");
  // Sin role duplicado: el anuncio accesible vive en la región global aria-live de Chat.tsx.
  expect(avisoError?.getAttribute("role")).toBeNull();
});

describe("Valoración de respuestas en el chat", () => {
  const S1 = "11111111-1111-4111-8111-111111111111";
  const T1 = "22222222-2222-4222-8222-222222222222";

  function streamNDJSON(eventos: unknown[], headers: Record<string, string> = {}) {
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const ev of eventos) controller.enqueue(encoder.encode(`${JSON.stringify(ev)}\n`));
        controller.close();
      },
    });
    return new Response(body, {
      status: 200,
      headers: { "Content-Type": "application/x-ndjson; charset=utf-8", ...headers },
    });
  }

  it("permite valorar tras recibir respuesta del chat y revierte con error visible si falla", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/historial") return Response.json({ conversaciones: [] });
      if (url === "/api/chat") {
        return streamNDJSON(
          [
            { tipo: "trozo", texto: "La oración simple tiene un solo verbo conjugado." },
            { tipo: "fin", estado: "ok", persistencia: "guardada" },
          ],
          { "x-sesion-id": S1, "x-turno-id": T1 },
        );
      }
      if (url === "/api/valoracion") {
        const body = JSON.parse(String(init?.body)) as { turnoId: string; valor: 1 | -1 | null };
        if (body.valor === -1) return new Response("No se pudo guardar", { status: 400 });
        return Response.json({ ok: true });
      }
      return Response.json({});
    });
    vi.stubGlobal("fetch", fetchMock);
    Element.prototype.scrollIntoView = vi.fn();

    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-1", inicio: inicioDe("2027-01-05") })));
    await clic("¿Cuándo llevan tilde las palabras agudas?↗");

    expect(contenedor.textContent).toContain("La oración simple tiene un solo verbo conjugado.");
    expect(contenedor.textContent).toContain("¿Te sirvió?");

    await clic("Sí, me sirvió");
    expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("true");
    expect(contenedor.querySelector("[data-estado-valoracion=guardada]")?.textContent).toBe("Gracias por tu valoración");
    expect(contenedor.querySelector("[aria-live=polite]")?.textContent).toBe("Gracias, quedó registrada tu valoración");
    expect(fetchMock).toHaveBeenCalledWith("/api/valoracion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turnoId: T1, valor: 1 }),
    });

    // Al hacer clic en "No me sirvió" cuando el servidor falla, revierte al estado previo (1) y muestra error visible.
    await clic("No me sirvió");
    expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("true");
    expect(boton("No me sirvió").getAttribute("aria-pressed")).toBe("false");
    expect(contenedor.querySelector("[data-estado-valoracion=error]")?.textContent)
      .toBe("No se pudo guardar tu valoración. Intenta de nuevo.");
    expect(contenedor.querySelector("[aria-live=polite]")?.textContent)
      .toBe("No se pudo guardar tu valoración. Intenta de nuevo.");

    // Volver a pulsar "Sí, me sirvió" quita la valoración (valor: null).
    await clic("Sí, me sirvió");
    expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("false");
    expect(contenedor.querySelector("[data-estado-valoracion=guardada]")?.textContent).toBe("Valoración quitada");
    expect(fetchMock).toHaveBeenCalledWith("/api/valoracion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turnoId: T1, valor: null }),
    });
  });

  it("mantiene el foco en el botón mientras guarda, ignora doble clic y limpia errores al cambiar de conversación", async () => {
    const ahora = Date.now();
    const conv1 = {
      id: "conv-1",
      title: "Conversación 1",
      updatedAt: ahora,
      sesionId: S1,
      messages: [
        { id: "u1", role: "user", content: "¿Qué es sujeto?", createdAt: ahora - 2000, turnoId: T1 },
        { id: "a1", role: "assistant", content: "El sujeto realiza la acción.", createdAt: ahora - 1000 },
      ],
    };
    const conv2 = {
      id: "conv-2",
      title: "Conversación 2",
      updatedAt: ahora - 5000,
      sesionId: "33333333-3333-4333-8333-333333333333",
      messages: [
        { id: "u2", role: "user", content: "Otra duda", createdAt: ahora - 6000, turnoId: "44444444-4444-4444-8444-444444444444" },
        { id: "a2", role: "assistant", content: "Otra respuesta.", createdAt: ahora - 5000 },
      ],
    };
    localStorage.setItem("chat-ia:conversations:alumno-3:conv-1", JSON.stringify(conv1));
    localStorage.setItem("chat-ia:conversations:alumno-3:conv-2", JSON.stringify(conv2));

    let resolverPost!: (res: Response) => void;
    let llamadasValoracion = 0;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/historial") return Promise.resolve(Response.json({ conversaciones: [] }));
      if (url === "/api/valoracion") {
        llamadasValoracion += 1;
        if (llamadasValoracion === 1) {
          return new Promise<Response>((resolver) => { resolverPost = resolver; });
        }
        return Promise.resolve(new Response("Error", { status: 400 }));
      }
      return Promise.resolve(Response.json({ ok: true }));
    }));
    Element.prototype.scrollIntoView = vi.fn();

    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-3" })));

    // Doble clic seguido antes de que responda el servidor: solo sale 1 POST y el foco no se pierde.
    const btnSi = boton("Sí, me sirvió");
    await act(async () => {
      btnSi.focus();
      btnSi.click();
    });
    expect(btnSi.getAttribute("aria-disabled")).toBe("true");
    expect(document.activeElement).toBe(btnSi);
    await act(async () => {
      btnSi.click();
    });
    expect(llamadasValoracion).toBe(1);

    await act(async () => resolverPost(Response.json({ ok: true })));
    expect(btnSi.getAttribute("aria-disabled")).toBe("false");
    expect(document.activeElement).toBe(btnSi);
    expect(contenedor.querySelector("[data-estado-valoracion=guardada]")?.textContent).toBe("Gracias por tu valoración");

    // Provocar un error y verificar que se limpia al cambiar de conversación.
    await clic("No me sirvió");
    expect(contenedor.querySelector("[data-estado-valoracion=error]")).not.toBeNull();
    await clic("Conversación 2");
    expect(contenedor.querySelector("[data-estado-valoracion=error]")).toBeNull();
    await clic("Conversación 1");
    expect(contenedor.querySelector("[data-estado-valoracion=error]")).toBeNull();
  });

  it("habilita la valoración en conversaciones locales sin turnoId al sincronizar con /api/historial", async () => {
    const ahora = Date.now();
    const convLocal = {
      id: "conv-vieja",
      title: "Soy Ana, ¿qué es tilde?",
      updatedAt: ahora,
      sesionId: S1,
      messages: [
        { id: "m-u1", role: "user", content: "Soy Ana, ¿qué es tilde?", createdAt: ahora - 2000 },
        { id: "m-a1", role: "assistant", content: "La tilde marca la sílaba tónica.", createdAt: ahora - 1000 },
      ],
    };
    localStorage.setItem("chat-ia:conversations:alumno-2:conv-vieja", JSON.stringify(convLocal));

    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === "/api/historial") {
        return Response.json({
          conversaciones: [{
            id: S1,
            title: "Soy [nombre], ¿qué es tilde?",
            updatedAt: ahora,
            sesionId: S1,
            messages: [
              { id: T1, role: "user", content: "Soy [nombre], ¿qué es tilde?", createdAt: ahora - 2000, turnoId: T1 },
              { id: "r1", role: "assistant", content: "La tilde marca la sílaba tónica.", createdAt: ahora - 1000, valoracion: 1 },
            ],
          }],
        });
      }
      return Response.json({ ok: true });
    }));
    Element.prototype.scrollIntoView = vi.fn();

    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-2" })));

    expect(contenedor.textContent).toContain("Soy Ana, ¿qué es tilde?");
    expect(contenedor.textContent).toContain("¿Te sirvió?");
    expect(boton("Sí, me sirvió").getAttribute("aria-pressed")).toBe("true");
  });

  it("conserva el estado guardando al cambiar y volver de conversación y no anuncia si la conversación no está activa", async () => {
    const ahora = Date.now();
    const conv1 = {
      id: "conv-1",
      title: "Conversación 1",
      updatedAt: ahora,
      sesionId: S1,
      messages: [
        { id: "u1", role: "user", content: "¿Qué es sujeto?", createdAt: ahora - 2000, turnoId: T1 },
        { id: "a1", role: "assistant", content: "El sujeto realiza la acción.", createdAt: ahora - 1000 },
      ],
    };
    const conv2 = {
      id: "conv-2",
      title: "Conversación 2",
      updatedAt: ahora - 5000,
      sesionId: "33333333-3333-4333-8333-333333333333",
      messages: [
        { id: "u2", role: "user", content: "Otra duda", createdAt: ahora - 6000, turnoId: "44444444-4444-4444-8444-444444444444" },
        { id: "a2", role: "assistant", content: "Otra respuesta.", createdAt: ahora - 5000 },
      ],
    };
    localStorage.setItem("chat-ia:conversations:alumno-4:conv-1", JSON.stringify(conv1));
    localStorage.setItem("chat-ia:conversations:alumno-4:conv-2", JSON.stringify(conv2));

    let resolverPost!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/historial") return Promise.resolve(Response.json({ conversaciones: [] }));
      if (url === "/api/valoracion") {
        return new Promise<Response>((resolver) => { resolverPost = resolver; });
      }
      return Promise.resolve(Response.json({ ok: true }));
    }));
    Element.prototype.scrollIntoView = vi.fn();

    await act(async () => raiz.render(h(Chat, { usuarioId: "alumno-4" })));
    await clic("Sí, me sirvió");
    expect(boton("Sí, me sirvió").getAttribute("aria-disabled")).toBe("true");

    // Cambia a conv-2 y vuelve a conv-1 mientras sigue guardando: los botones siguen deshabilitados.
    await clic("Conversación 2");
    await clic("Conversación 1");
    expect(boton("Sí, me sirvió").getAttribute("aria-disabled")).toBe("true");

    // Cambia a conv-2 y se resuelve el guardado de conv-1: no anuncia para conv-2.
    await clic("Conversación 2");
    await act(async () => resolverPost(Response.json({ ok: true })));
    expect(contenedor.querySelector("[aria-live=polite]")?.textContent).toBe("");

    // Desmontar mientras un guardado sigue pendiente no lanza errores.
    await clic("Sí, me sirvió");
    await act(async () => raiz.unmount());
    await act(async () => resolverPost(Response.json({ ok: true })));
    raiz = createRoot(contenedor);
  });

  it("enlaza el grupo de valoración con la pregunta visible mediante aria-labelledby", async () => {
    await act(async () => raiz.render(
      h(MessageBubble, {
        message: { id: "respuesta", role: "assistant", content: "Respuesta", createdAt: 0 },
        turnoValorable: T1,
        onValorar: vi.fn(),
      }),
    ));
    const grupo = contenedor.querySelector("[role=group]");
    const id = grupo?.getAttribute("aria-labelledby");
    expect(id).toBeTruthy();
    expect(document.getElementById(id!)?.textContent).toBe("¿Te sirvió?");
  });
});

it("anuncia el rechazo del portapapeles y confirma solo después de escribir", async () => {
  const escribir = vi.fn().mockRejectedValueOnce(new Error("Permiso denegado"));
  let terminar!: () => void;
  escribir.mockReturnValueOnce(new Promise<void>((resolver) => { terminar = resolver; }));
  vi.spyOn(window, "navigator", "get").mockReturnValue(Object.create(navigator, {
    clipboard: { value: { writeText: escribir } },
  }));
  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0 },
    }),
  ));
  const iconoOriginal = boton("Copiar respuesta").innerHTML;
  await clic("Copiar respuesta");
  expect(escribir).toHaveBeenCalledWith("Una respuesta de EDÜKA");
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("No se pudo copiar la respuesta.");
  expect(boton("Copiar respuesta").innerHTML).toBe(iconoOriginal);
  await clic("Copiar respuesta");
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("");
  await act(async () => terminar());
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("Copiado");
});

describe("Logo institucional UP", () => {
  it("LogoUpHorizontal respeta los tonos claro, navy y auto", async () => {
    await act(async () => raiz.render(h(LogoUpHorizontal, { tono: "claro" })));
    let imgs = [...contenedor.querySelectorAll("img")];
    expect(imgs).toHaveLength(1);
    expect(imgs[0].getAttribute("src")).toContain("logo-up-horizontal-claro.png");
    expect(imgs[0].getAttribute("alt")).toBe("Universidad del Pacífico");

    await act(async () => raiz.render(h(LogoUpHorizontal, { tono: "navy" })));
    imgs = [...contenedor.querySelectorAll("img")];
    expect(imgs).toHaveLength(1);
    expect(imgs[0].getAttribute("src")).toContain("logo-up-horizontal.png");
    expect(imgs[0].getAttribute("alt")).toBe("Universidad del Pacífico");

    await act(async () => raiz.render(h(LogoUpHorizontal)));
    imgs = [...contenedor.querySelectorAll("img")];
    expect(imgs).toHaveLength(2);
    expect(imgs.map((img) => img.getAttribute("src"))).toEqual([
      expect.stringContaining("logo-up-horizontal.png"),
      expect.stringContaining("logo-up-horizontal-claro.png"),
    ]);
    expect(imgs.every((img) => img.getAttribute("alt") === "Universidad del Pacífico")).toBe(true);
  });

  it("la tarjeta de bienvenida del chat muestra el logo horizontal claro de la UP", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ conversaciones: [] })));
    await act(async () => raiz.render(h(Chat, { usuarioId: "bienvenida" })));

    const firma = contenedor.querySelector(".pluma-welcome-institucional");
    expect(firma).not.toBeNull();
    const logo = firma?.querySelector("img");
    expect(logo?.getAttribute("src")).toContain("logo-up-horizontal-claro.png");
    expect(logo?.getAttribute("alt")).toBe("Universidad del Pacífico");
    expect(firma?.textContent).toContain("Material del curso");
  });
});

describe("Sopa de letras del quiz", () => {
  const item = { id: "s", tema: "adverbio", formato: "sopa" as const, enunciado: "Encuentre los adverbios.",
    texto: "YAXCERCA\nSXXXXXXX\nIXISAXXX", campos: [{ id: "0", etiqueta: "Palabras encontradas", opciones: [] }] };

  it("arma la palabra con la primera y la última letra, la resalta y deja quitarla", async () => {
    let valor = "";
    const pintar = () => act(async () => raiz.render(h(RespuestaQuiz, {
      item, valores: { "0": valor }, ocupado: false, elegir: (_id: string, v: string) => { valor = v; },
    })));
    await pintar();
    await clic("Fila 1, columna 4: C");
    expect(boton("Fila 1, columna 4: C").getAttribute("aria-pressed")).toBe("true");
    await clic("Fila 1, columna 8: A");
    expect(valor).toBe("cerca");
    await pintar();
    expect(boton("Fila 1, columna 6: R").className).toContain("hallada");
    // Un tramo torcido no agrega nada y avisa.
    await clic("Fila 1, columna 1: Y");
    await clic("Fila 2, columna 3: X");
    expect(valor).toBe("cerca");
    expect(contenedor.querySelector(".quiz-sopa-aviso")?.textContent).toMatch(/misma fila, columna o diagonal/);
    await clic("Quitar cerca");
    expect(valor).toBe("");
  });
});

describe("Botón de sugerencias en la cabecera", () => {
  const enviarDesdeCabecera = async (texto: string) => {
    await clic("Sugerencias");
    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
    await act(async () => {
      setter.call(campo, texto);
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    await act(async () => {
      dialogo.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    });
  };

  it("manda el mensaje en el chat, el quiz abierto y la práctica abierta", async () => {
    const UUID_TURNO = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f11";
    const UUID_QUIZ = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f12";
    const UUID_PRACTICA = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f13";
    const ahora = Date.now();
    localStorage.setItem("chat-ia:conversations:sug-cab:c1", JSON.stringify({
      id: "c1",
      title: "Coma vocativa",
      updatedAt: ahora,
      messages: [
        { id: "m1", role: "user", content: "¿Cómo va la coma?", createdAt: ahora - 1000, turnoId: UUID_TURNO },
        { id: "m2", role: "assistant", content: "Separa el vocativo.", createdAt: ahora },
      ],
    }));

    const enviadas: Array<Record<string, unknown>> = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/sugerencias") {
        enviadas.push(JSON.parse(String(init?.body)));
        return Response.json({ ok: true });
      }
      if (url === "/api/quiz") {
        if (init?.method !== "POST") {
          return Response.json({ intentos: [{ id: UUID_QUIZ, titulo: "Quiz de coma", terminado: false }], proxima: null });
        }
        return Response.json({
          id: UUID_QUIZ,
          titulo: "Quiz de coma",
          secciones: [{
            titulo: "Coma",
            puntos: 2,
            items: [{
              id: "coma-01",
              tema: "coma",
              formato: "eleccion",
              enunciado: "Elige la oración correcta.",
              texto: "",
              campos: [{ id: "c1", etiqueta: "Opción", opciones: ["A", "B"] }],
            }],
          }],
          tiempos: [10, 15, 20],
          respuestas: {},
          posicion: 0,
          restante: 600_000,
          finaliza: Date.now() + 600_000,
          servidor: Date.now(),
          resultados: null,
          entregado: false,
          version: 1,
        });
      }
      if (url === "/api/practica") {
        return Response.json({
          practicaId: UUID_PRACTICA,
          version: 1,
          vista: {
            tema: "Párrafo y oración",
            fase: "principal",
            caso: 1,
            total: 3,
            pregunta: "¿Cuál es la idea principal?",
            mensajes: [],
            acciones: ["responder"],
            ideas: [],
          },
        });
      }
      return Response.json({ conversaciones: [] });
    }));

    await act(async () => raiz.render(h(Chat, { usuarioId: "sug-cab" })));

    // 1. Chat: manda pantalla «chat» y el turnoId del último mensaje.
    await enviarDesdeCabecera("Sugerencia en chat");
    expect(enviadas[0]).toMatchObject({ pantalla: "chat", turnoId: UUID_TURNO, texto: "Sugerencia en chat" });

    // 2. Quiz abierto: manda pantalla «quiz», quizId, preguntaId y tema.
    await clic("Quiz");
    const intentoBtn = [...contenedor.querySelectorAll<HTMLButtonElement>(".quiz-intento")][0]!;
    await act(async () => intentoBtn.click());
    await enviarDesdeCabecera("Sugerencia en quiz");
    expect(enviadas[1]).toMatchObject({
      pantalla: "quiz",
      quizId: UUID_QUIZ,
      preguntaId: "coma-01",
      tema: "coma",
      texto: "Sugerencia en quiz",
    });

    // 3. Práctica abierta: manda pantalla «practica», practicaId y tema.
    await clic("Practicar");
    const temaBtn = contenedor.querySelector<HTMLButtonElement>(".practica-temas button")!;
    await act(async () => temaBtn.click());
    await enviarDesdeCabecera("Sugerencia en práctica");
    expect(enviadas[2]).toMatchObject({
      pantalla: "practica",
      practicaId: UUID_PRACTICA,
      tema: "estructura",
      texto: "Sugerencia en práctica",
    });
  });
});
