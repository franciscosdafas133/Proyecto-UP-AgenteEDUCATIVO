// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { corregido, estadoQuiz, vistaQuiz } from "@/lib/quiz-practico";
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

it("al reabrir un quiz entregado, muestra por grupos los resultados con `grupos` y los demás como antes", async () => {
  // Salidas de `quiz_practico.corregir` sobre oraciones inventadas.
  const comun = { tema: "predicado", formato: "sintaxis", maximo: 1, tipoError: "Categorías gramaticales", faltas: [] };
  const { resultados } = corregido.parse({ ok: true, resultados: [
    { ...comun, id: "medio", puntos: 4 / 7, fraccion: 4 / 7, mal: ["3-3", "4-6", "7-8"],
      clave: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C;1-1:N;2-2:N;3-3:OD;4-8:C" }, explicacion: "Explicación de medio.",
      grupos: [{ inicio: 0, fin: 0, sigla: "C", puntos: 1 }, { inicio: 1, fin: 1, sigla: "N", puntos: 1 },
        { inicio: 3, fin: 3, sigla: "OI", puntos: 0 }, { inicio: 4, fin: 6, sigla: "C", puntos: 0.5 },
        { inicio: 7, fin: 8, sigla: "PO", puntos: -0.5 }] },
    { ...comun, id: "vacio", puntos: 0, fraccion: 0, mal: ["limite"],
      clave: { limite: "2 S/P", grupos: "0-0:MD;1-1:N;2-2:N;4-4:C" }, explicacion: "Explicación de vacio.", grupos: [] },
    { ...comun, id: "solo-limite", puntos: 0.5, fraccion: 0.5, mal: ["0-0"], pendiente: "alternativas",
      clave: { limite: "OU – P", grupos: "" }, explicacion: "Explicación de solo-limite.",
      grupos: [{ inicio: 0, fin: 0, sigla: "N", puntos: -0.5 }] },
    { ...comun, id: "viejo", puntos: 2 / 3, fraccion: 2 / 3, mal: ["1"],
      clave: { limite: "ST/P", 0: "N", 1: "C" }, explicacion: "Explicación de viejo." },
  ] });
  const siglas = ["N", "OD", "C"];
  const vistas = Object.entries({
    medio: "Ayer Lucía compró flores frente a la plaza principal.", vacio: "Mis primos viajaron a Tarma.",
    "solo-limite": "Llovió toda la noche.", viejo: "Llegó tarde.",
  }).map(([id, texto]) => ({
    id, tema: "predicado", formato: "sintaxis", enunciado: `Analice ${id}.`, texto,
    campos: [{ id: "limite", etiqueta: "Límite entre sujeto y predicado", opciones: ["ST/P", "OU – P"] },
      ...texto.split(" ").map((palabra, i) => ({ id: String(i), etiqueta: palabra, opciones: siglas }))],
  }));
  // Lo guardado en la base pasa por el esquema antes de volver al navegador.
  const estado = estadoQuiz.parse(JSON.parse(JSON.stringify({
    secciones: [{ titulo: "Sintaxis", puntos: 4, items: vistas }], vistas, tiempos: [10, 15, 20],
    respuestas: {
      medio: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C;1-1:N;3-3:OI;4-6:C;7-8:PO" },
      vacio: { limite: "", limite2: "" }, // Pregunta sin tocar: la respuesta no trae `grupos`, el resultado sí.
      "solo-limite": { limite: "OU – P", limite2: "", grupos: "0-0:N" },
      viejo: { limite: "ST/P", limite2: "", 0: "N", 1: "OD" },
    },
    posicion: 0, restante: 0, finaliza: null, resultados, entregado: true,
  })));
  const id = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f11";
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(vistaQuiz(id, "Quiz de sintaxis", 2, estado))));
  await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: id, onSalir: vi.fn() })));

  const [medio, vacio, soloLimite, viejo] = [...contenedor.querySelectorAll(".practica-tarjeta")].slice(1);
  for (const [i, tarjeta] of [medio, vacio, soloLimite, viejo].entries()) {
    expect(tarjeta.querySelector("h2")!.textContent).toBe(vistas[i].enunciado);
    expect(tarjeta.querySelector(".practica-fase")!.textContent).toContain(" / 1");
    expect(tarjeta.textContent).toContain(resultados[i].explicacion);
    expect(tarjeta.textContent).toContain("¿Ves un error en esta pregunta?");
    expect([...tarjeta.querySelectorAll("h3")].filter((t) => t.textContent === "Respuesta correcta")).toHaveLength(1);
  }

  const filas = (tarjeta: Element) => [...tarjeta.querySelectorAll(".ag-resultado-bloque:first-child .ag-res-linea")]
    .map((f) => f.textContent);
  expect(filas(medio)).toEqual([
    "✓ CorrectoSujeto: «Lucía»", "✓ Correcto«Ayer» · C · circunstancia", "✓ Correcto«Lucía» · N · núcleo",
    "✗ Incorrecto«flores» · OI · objeto indirecto", "~ A medias«frente a la» · C · circunstancia",
    "✗ Incorrecto«plaza principal» · PO · predicativo objetivo",
  ]);
  expect(medio.querySelector(".ag-resultado-correcto")!.textContent).toContain("«frente a la plaza principal» · C · circunstancia");
  expect(medio.textContent).not.toContain("Sin respuesta");

  expect(filas(vacio)).toEqual(["✗ IncorrectoNo marcaste el sujeto."]);
  expect(vacio.textContent).toContain("No marcaste grupos.");
  expect(vacio.querySelector(".ag-resultado-correcto")!.textContent).toContain("Sujeto: «Mis primos»");

  expect(soloLimite.textContent).toContain("La revisión de otras respuestas quedó pendiente.");
  expect(soloLimite.querySelector(".ag-resultado-correcto")!.textContent).toContain("Oración unimembre");
  expect(soloLimite.querySelector(".ag-resultado-correcto .ag-res-lista")).toBeNull();

  expect(viejo.querySelector(".ag-resultado")).toBeNull();
  expect([...viejo.querySelectorAll("li")].map((li) => li.textContent?.split(" · ")[0]))
    .toEqual(["tarde.", "Llegó", "tarde.", "Límite entre sujeto y predicado"]);
});

const ID_SINTAXIS = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f12";

/** Abre un quiz de dos preguntas de sintaxis con el sujeto ya marcado y anota cada envío que no es borrador. */
async function abrirSintaxis(restante = 600_000, posicion = 0) {
  const envios: { accion: string; respuestas: Record<string, Record<string, string>> }[] = [];
  const texto = "Lucía compró flores rojas ayer.";
  const vistas = ["uno", "dos"].map((id) => ({
    id, tema: "predicado", formato: "sintaxis", enunciado: `Analice ${id}.`, texto,
    campos: [{ id: "limite", etiqueta: "Límite", opciones: ["1 S/P"] },
      ...texto.split(" ").map((palabra, i) => ({ id: String(i), etiqueta: palabra, opciones: ["N", "OD", "C"] }))],
  }));
  let estado = estadoQuiz.parse({
    secciones: [{ titulo: "Sintaxis", puntos: 2, items: vistas }], vistas, tiempos: [10, 15, 20],
    respuestas: { [vistas[posicion].id]: { limite: "1 S/P", limite2: "", grupos: "" } },
    posicion, restante, finaliza: Date.now() + restante, resultados: null,
  });
  let version = 1;
  vi.stubGlobal("fetch", vi.fn(async (_: string, opciones: RequestInit = {}) => {
    if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
    const cuerpo = JSON.parse(String(opciones.body));
    if (cuerpo.accion !== "abrir") {
      version += 1;
      if (cuerpo.accion !== "borrador") envios.push(cuerpo);
      estado = { ...estado, respuestas: cuerpo.respuestas, posicion: cuerpo.posicion, entregado: cuerpo.accion === "entregar",
        finaliza: cuerpo.accion === "pausar" ? null : estado.finaliza };
    }
    return Response.json(vistaQuiz(ID_SINTAXIS, "Quiz de sintaxis", version, estado));
  }));
  await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_SINTAXIS, onSalir: vi.fn() })));
  return envios;
}

const pulsar = (texto: string) => act(async () =>
  [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto)!.click());
const tocarPalabra = (i: number) => act(async () =>
  contenedor.querySelectorAll<HTMLButtonElement>("button.ag-palabra")[i].click());
/** Cambia el menú que tiene el foco, como las flechas del teclado en Windows. */
const cambiarEnfocado = (valor: string) => act(async () => {
  const menu = document.activeElement as HTMLSelectElement;
  expect(menu.tagName).toBe("SELECT");
  menu.value = valor;
  menu.dispatchEvent(new Event("change", { bubbles: true }));
});

it.each([
  ["Siguiente", "guardar", () => pulsar("Siguiente")],
  ["Anterior", "guardar", () => pulsar("Anterior")],
  ["Pausar", "pausar", () => pulsar("Pausar")],
  ["Entregar", "entregar", async () => { await pulsar("Entregar"); await pulsar("Confirmar entrega"); }],
  ["fin del tiempo", "entregar", () => act(async () => { await vi.advanceTimersByTimeAsync(1_000); })],
] as const)("tras elegir la función, %s envía el grupo sin otro paso", async (nombre, accion, seguir) => {
  vi.useFakeTimers();
  try {
    const envios = await abrirSintaxis(nombre === "fin del tiempo" ? 300 : undefined, nombre === "Anterior" ? 1 : 0);
    await tocarPalabra(2);
    await tocarPalabra(3);
    await cambiarEnfocado("OD");
    expect(envios).toEqual([]);
    await seguir();
    expect(envios.map((e) => [e.accion, e.respuestas[nombre === "Anterior" ? "dos" : "uno"].grupos])).toEqual([[accion, "2-3:OD"]]);
  } finally {
    vi.useRealTimers();
  }
});

it("cambiar varias veces seguidas la función deja un solo grupo con el último valor", async () => {
  const envios = await abrirSintaxis();
  await tocarPalabra(4);
  await tocarPalabra(4);
  const menu = document.activeElement;
  for (const sigla of ["N", "OD", "C"]) {
    await cambiarEnfocado(sigla);
    expect(document.activeElement).toBe(menu);
  }
  expect(contenedor.querySelectorAll(".ag-palabra-sigla")).toHaveLength(1);
  await pulsar("Siguiente");
  expect(envios[0].respuestas.uno.grupos).toBe("4-4:C");
});
