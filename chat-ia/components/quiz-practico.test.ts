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

it("reemplaza «Copiar datos de diagnóstico» por el botón de sugerencia de la pregunta", async () => {
  const quizId = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f09";
  let sugerenciaEnviada: Record<string, unknown> | undefined;
  vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
    if (url === "/api/sugerencias") {
      sugerenciaEnviada = JSON.parse(String(opciones.body));
      return Response.json({ ok: true });
    }
    if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
    return Response.json({
      id: quizId,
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
  }));

  await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: quizId, onSalir: vi.fn() })));
  expect(contenedor.textContent).not.toContain("Copiar datos de diagnóstico");

  const boton = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
  expect(boton).toBeTruthy();
  await act(async () => boton.click());

  const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
  const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
  await act(async () => {
    setter.call(campo, "Falta una opción");
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => dialogo.querySelector("form")!.requestSubmit());

  expect(sugerenciaEnviada).toMatchObject({
    pantalla: "quiz",
    quizId,
    preguntaId: "coma-01",
    tema: "coma",
    texto: "Falta una opción",
  });
});

it("conserva el borrador de sugerencia al acabarse el tiempo del quiz y lo recupera en Resultados", async () => {
  vi.useFakeTimers();
  const quizId = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f10";
  const base = Date.now();
  const item = {
    id: "coma-01",
    tema: "coma",
    formato: "eleccion",
    enunciado: "Elige la oración correcta.",
    texto: "",
    campos: [{ id: "c1", etiqueta: "Opción", opciones: ["A", "B"] }],
  };
  let sugerenciaEnviada: Record<string, unknown> | undefined;

  vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
    if (url === "/api/sugerencias") {
      sugerenciaEnviada = JSON.parse(String(opciones.body));
      return Response.json({ ok: true });
    }
    if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
    const cuerpo = JSON.parse(String(opciones.body));
    if (cuerpo.accion === "entregar") {
      return Response.json({
        id: quizId,
        titulo: "Quiz de coma",
        secciones: [{ titulo: "Coma", puntos: 2, items: [item] }],
        tiempos: [10, 15, 20],
        respuestas: {},
        posicion: 0,
        restante: 0,
        finaliza: null,
        servidor: Date.now(),
        resultados: [{
          id: "coma-01",
          tema: "coma",
          formato: "eleccion",
          puntos: 0,
          maximo: 2,
          tipoError: "Puntuación",
          fraccion: 0,
          mal: ["c1"],
          faltas: [],
          clave: { c1: "A" },
          explicacion: "Lleva coma vocativa.",
        }],
        entregado: true,
        version: 2,
      });
    }
    return Response.json({
      id: quizId,
      titulo: "Quiz de coma",
      secciones: [{ titulo: "Coma", puntos: 2, items: [item] }],
      tiempos: [10, 15, 20],
      respuestas: {},
      posicion: 0,
      restante: 1_000,
      finaliza: base + 1_000,
      servidor: base,
      resultados: null,
      entregado: false,
      version: 1,
    });
  }));

  try {
    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: quizId, onSalir: vi.fn() })));
    const botonPregunta = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonPregunta.click());

    const campoInicial = document.querySelector<HTMLTextAreaElement>('[role="dialog"] textarea')!;
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
    await act(async () => {
      setter.call(campoInicial, "Ambas opciones parecen válidas");
      campoInicial.dispatchEvent(new Event("input", { bubbles: true }));
    });

    // Vence el reloj con la caja abierta: se entrega y aparece Resultados.
    await act(async () => {
      vi.advanceTimersByTime(1_500);
      await Promise.resolve();
    });
    expect(contenedor.textContent).toContain("Resultado");

    // En Resultados, el borrador se recupera y se envía con la referencia de la pregunta.
    const botonResultado = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonResultado.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campoRecuperado = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    expect(campoRecuperado.value).toBe("Ambas opciones parecen válidas");
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    expect(sugerenciaEnviada).toMatchObject({
      pantalla: "quiz",
      quizId,
      preguntaId: "coma-01",
      tema: "coma",
      texto: "Ambas opciones parecen válidas",
    });
  } finally {
    vi.useRealTimers();
  }
});

it("si el tiempo vence mientras se envía la sugerencia, limpia el borrador al guardarse y conserva el solicitudId si falla", async () => {
  const quizId = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f11";
  const item = {
    id: "coma-01",
    tema: "coma",
    formato: "eleccion",
    enunciado: "Elige la oración correcta.",
    texto: "",
    campos: [{ id: "c1", etiqueta: "Opción", opciones: ["A", "B"] }],
  };
  const vistaActiva = (base: number) => ({
    id: quizId,
    titulo: "Quiz de coma",
    secciones: [{ titulo: "Coma", puntos: 2, items: [item] }],
    tiempos: [10, 15, 20],
    respuestas: {},
    posicion: 0,
    restante: 1_000,
    finaliza: base + 1_000,
    servidor: base,
    resultados: null,
    entregado: false,
    version: 1,
  });
  const vistaResultados = () => ({
    id: quizId,
    titulo: "Quiz de coma",
    secciones: [{ titulo: "Coma", puntos: 2, items: [item] }],
    tiempos: [10, 15, 20],
    respuestas: {},
    posicion: 0,
    restante: 0,
    finaliza: null,
    servidor: Date.now(),
    resultados: [{
      id: "coma-01",
      tema: "coma",
      formato: "eleccion",
      puntos: 0,
      maximo: 2,
      tipoError: "Puntuación",
      fraccion: 0,
      mal: ["c1"],
      faltas: [],
      clave: { c1: "A" },
      explicacion: "Lleva coma vocativa.",
    }],
    entregado: true,
    version: 2,
  });
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;

  // 1) El envío termina con éxito después de que venció el tiempo: en Resultados el borrador ya quedó limpio.
  vi.useFakeTimers();
  try {
    const base = Date.now();
    let resolverSugerencia!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
      if (url === "/api/sugerencias") {
        return new Promise<Response>((ok) => { resolverSugerencia = ok; });
      }
      if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
      const cuerpo = JSON.parse(String(opciones.body));
      return Response.json(cuerpo.accion === "entregar" ? vistaResultados() : vistaActiva(base));
    }));

    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: quizId, onSalir: vi.fn() })));
    const botonPregunta = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonPregunta.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      setter.call(campo, "Falta una coma en el enunciado");
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    // Vence el reloj mientras la petición de sugerencia sigue en vuelo.
    await act(async () => {
      vi.advanceTimersByTime(1_500);
      await Promise.resolve();
    });
    expect(contenedor.textContent).toContain("Resultado");

    // La sugerencia termina guardándose con el componente anterior ya desmontado.
    await act(async () => {
      resolverSugerencia(Response.json({ ok: true }));
      await Promise.resolve();
    });

    const botonResultado = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonResultado.click());
    expect(document.querySelector<HTMLTextAreaElement>('[role="dialog"] textarea')!.value).toBe("");
  } finally {
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    vi.useRealTimers();
  }

  // 2) El envío falla después de que venció el tiempo: en Resultados conserva texto y solicitudId para no duplicar.
  vi.useFakeTimers();
  try {
    const base = Date.now();
    const cuerpos: Record<string, unknown>[] = [];
    let rechazarSugerencia!: (err: unknown) => void;
    vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
      if (url === "/api/sugerencias") {
        cuerpos.push(JSON.parse(String(opciones.body)));
        if (cuerpos.length === 1) {
          return new Promise<Response>((_, err) => { rechazarSugerencia = err; });
        }
        return Response.json({ ok: true });
      }
      if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
      const cuerpo = JSON.parse(String(opciones.body));
      return Response.json(cuerpo.accion === "entregar" ? vistaResultados() : vistaActiva(base));
    }));

    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: quizId, onSalir: vi.fn() })));
    const botonPregunta = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonPregunta.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      setter.call(campo, "La clave parece invertida");
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    await act(async () => {
      vi.advanceTimersByTime(1_500);
      await Promise.resolve();
    });
    expect(contenedor.textContent).toContain("Resultado");

    await act(async () => {
      rechazarSugerencia(new Error("sin red"));
      await Promise.resolve();
    });

    const botonResultado = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
    await act(async () => botonResultado.click());
    const dialogoResultado = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(dialogoResultado.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("La clave parece invertida");
    expect(dialogoResultado.querySelector('[role="alert"]')?.textContent).toBe("No se pudo enviar tu sugerencia. Inténtalo otra vez.");

    await act(async () => dialogoResultado.querySelector("form")!.requestSubmit());
    expect(cuerpos).toHaveLength(2);
    expect(typeof cuerpos[0].solicitudId).toBe("string");
    expect(cuerpos[1].solicitudId).toBe(cuerpos[0].solicitudId);
  } finally {
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    vi.useRealTimers();
  }

  // 3) El alumno cambia el texto en Resultados antes de que se confirme el envío: lo nuevo queda y sale con otro id.
  vi.useFakeTimers();
  try {
    const base = Date.now();
    const cuerpos: Record<string, unknown>[] = [];
    let resolverSugerencia!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
      if (url === "/api/sugerencias") {
        cuerpos.push(JSON.parse(String(opciones.body)));
        if (cuerpos.length === 1) return new Promise<Response>((ok) => { resolverSugerencia = ok; });
        return Response.json({ ok: true });
      }
      if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
      const cuerpo = JSON.parse(String(opciones.body));
      return Response.json(cuerpo.accion === "entregar" ? vistaResultados() : vistaActiva(base));
    }));
    const abrir = async () => {
      const boton = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("¿Ves un error en esta pregunta?"))!;
      await act(async () => boton.click());
      return document.querySelector<HTMLElement>('[role="dialog"]')!;
    };
    const escribir = (dialogo: HTMLElement, valor: string) => act(async () => {
      const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
      setter.call(campo, valor);
      campo.dispatchEvent(new Event("input", { bubbles: true }));
    });

    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: quizId, onSalir: vi.fn() })));
    const dialogo = await abrir();
    await escribir(dialogo, "Primera sugerencia");
    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    await act(async () => {
      vi.advanceTimersByTime(1_500);
      await Promise.resolve();
    });
    expect(contenedor.textContent).toContain("Resultado");

    const dialogoResultado = await abrir();
    expect(dialogoResultado.querySelector('[role="alert"]')).toBeNull();
    await escribir(dialogoResultado, "Otra sugerencia distinta");
    await act(async () => {
      resolverSugerencia(Response.json({ ok: true }));
      await Promise.resolve();
    });
    expect(dialogoResultado.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("Otra sugerencia distinta");

    await act(async () => dialogoResultado.querySelector("form")!.requestSubmit());
    expect(cuerpos).toHaveLength(2);
    expect(cuerpos[1].texto).toBe("Otra sugerencia distinta");
    expect(typeof cuerpos[1].solicitudId).toBe("string");
    expect(cuerpos[1].solicitudId).not.toBe(cuerpos[0].solicitudId);

    // Confirmado el segundo envío, la caja sí queda vacía.
    await act(async () => [...dialogoResultado.querySelectorAll("button")].find((b) => b.textContent === "Enviar otra")!.click());
    expect(dialogoResultado.querySelector<HTMLTextAreaElement>("textarea")!.value).toBe("");
  } finally {
    vi.useRealTimers();
  }
});
