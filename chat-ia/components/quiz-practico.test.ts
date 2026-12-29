// @vitest-environment jsdom

import { act, createElement as h, createRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aceptaRespuestas, corregido, estadoQuiz, GRACIA_ENTREGA_MS, limpiarRespuestas, vistaQuiz } from "@/lib/quiz-practico";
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
  sessionStorage.clear();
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
  expect(contenedor.textContent).toContain("no incluye redacción");
  expect(contenedor.textContent).not.toContain("análisis sintáctico");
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

it("al reabrir un quiz entregado, muestra por grupos los resultados con `grupos` y los demás por campo", async () => {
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
    expect(tarjeta.textContent).toContain("Respuesta correcta");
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
  expect([...viejo.querySelectorAll("li")].map((li) => li.textContent)).toEqual([
    "✓ CorrectoLímite entre sujeto y predicadoSujeto tácito (ST/P)", "✓ CorrectoLlegóN", "✗ Incorrectotarde.ODRespuesta correcta: C"]);
  expect([medio, vacio, soloLimite, viejo].map((t) => t.querySelector(".rp-estado")?.textContent))
    .toEqual(["~ A medias", "– Sin respuesta", undefined, "~ A medias"]);
});

const ID_SINTAXIS = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f12";

/** Abre un quiz de dos preguntas de sintaxis con el sujeto ya marcado y anota cada envío. */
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
      envios.push(cuerpo);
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
  ["Siguiente", "borrador", () => pulsar("Siguiente")],
  ["Anterior", "borrador", () => pulsar("Anterior")],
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
    const ultimo = envios.at(-1)!;
    expect([ultimo.accion, ultimo.respuestas[nombre === "Anterior" ? "dos" : "uno"].grupos]).toEqual([accion, "2-3:OD"]);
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

it("al cambiar de pregunta con el menú de función abierto, el grupo se queda en su pregunta", async () => {
  const envios = await abrirSintaxis();
  await tocarPalabra(2);
  await tocarPalabra(3);
  await cambiarEnfocado("OD");
  await pulsar("Siguiente");
  expect(contenedor.textContent).toContain("Analice dos.");
  expect(contenedor.querySelectorAll(".ag-palabra-sigla, .ag-menu-funcion")).toHaveLength(0);
  expect(envios.at(-1)!.respuestas.dos?.grupos ?? "").toBe("");
  await pulsar("Anterior");
  expect(contenedor.querySelector(".ag-palabra-sigla")!.textContent).toBe("OD");
  expect(envios.at(-1)!.respuestas.uno.grupos).toBe("2-3:OD");
});

const ID_CINCO = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f13";
const AVISO = "No se guardó tu última respuesta. Se volverá a intentar.";
type Envio = { accion: string; posicion: number; version: number; respuestas: Record<string, Record<string, string>> };

/** Servidor de cinco preguntas que guarda de verdad. `turnos` decide, en orden, qué pasa con cada envío que no es abrir. */
function servidorQuiz(restante = 600_000) {
  const vistas = [1, 2, 3, 4, 5].map((n) => ({
    id: `p${n}`, tema: "coma", formato: "texto", enunciado: `Pregunta número ${n}.`, texto: "",
    campos: [{ id: "c", etiqueta: "Respuesta", opciones: [] }],
  }));
  const s = {
    envios: [] as Envio[], turnos: [] as ("red" | "perdida" | "login" | number | Promise<void>)[], enCurso: 0, maximo: 0, version: 1,
    aperturas: 0, lecturasCaidas: 0, reanudarPerdidos: 0,
    estado: estadoQuiz.parse({
      secciones: [{ titulo: "Coma", puntos: 5, items: vistas }], vistas, tiempos: [10, 15, 20], respuestas: {},
      posicion: 0, restante, finaliza: Date.now() + restante, resultados: null,
    }),
  };
  vi.stubGlobal("fetch", vi.fn(async (_: string, opciones: RequestInit = {}) => {
    if (opciones.method !== "POST") return Response.json({ intentos: [], proxima: null });
    const cuerpo = JSON.parse(String(opciones.body));
    // Como la ruta: pasada la gracia, cualquier acción cierra con lo ya guardado.
    const cerrarTarde = () => {
      if (s.estado.finaliza === null || aceptaRespuestas(s.estado, Date.now())) return false;
      s.version += 1;
      s.estado = { ...s.estado, entregado: true, finaliza: null };
      return true;
    };
    if (cuerpo.accion === "abrir") {
      s.aperturas += 1;
      if (s.aperturas > 1 && s.lecturasCaidas-- > 0) throw new TypeError("Failed to fetch");
      cerrarTarde();
    } else if (cuerpo.accion === "reanudar") {
      if (!s.estado.entregado && !cerrarTarde()) {
        if (s.estado.finaliza !== null) return Response.json({ error: "El quiz no está en pausa." }, { status: 409 });
        s.version += 1;
        s.estado = { ...s.estado, finaliza: Date.now() + restante };
        if (s.reanudarPerdidos-- > 0) throw new TypeError("Failed to fetch");
      }
    } else {
      s.envios.push(cuerpo);
      s.maximo = Math.max(s.maximo, ++s.enCurso);
      const turno = s.turnos.shift();
      try {
        if (turno === "red") throw new TypeError("Failed to fetch");
        if (typeof turno === "number") return Response.json({ error: `Error ${turno}.` }, { status: turno });
        // Lo que ve fetch cuando el middleware manda el pedido a /login.
        if (turno === "login") return Object.defineProperties(new Response("<html>Ingreso</html>"), {
          redirected: { value: true }, url: { value: "http://localhost/login" },
        });
        await turno;
      } finally {
        s.enCurso -= 1;
      }
      if (!s.estado.entregado || cuerpo.accion === "entregar") {
        if (cuerpo.version !== s.version) return Response.json({ error: "Este quiz cambió en otra pestaña." }, { status: 409 });
        if (!s.estado.entregado && s.estado.finaliza === null) {
          return Response.json({ error: "Inicia el reloj para responder." }, { status: 409 });
        }
        if (!s.estado.entregado && !cerrarTarde()) {
          s.version += 1;
          s.estado = { ...s.estado, respuestas: limpiarRespuestas(s.estado, cuerpo.respuestas), posicion: cuerpo.posicion,
            entregado: cuerpo.accion === "entregar", finaliza: cuerpo.accion === "borrador" ? s.estado.finaliza : null };
        }
      }
      // El servidor guardó, pero la respuesta no llegó.
      if (turno === "perdida") throw new TypeError("Failed to fetch");
    }
    return Response.json(vistaQuiz(ID_CINCO, "Quiz de coma", s.version, s.estado));
  }));
  return s;
}
const montar = () => act(async () =>
  raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_CINCO, onSalir: vi.fn() })));
const numeroPregunta = () => contenedor.querySelector(".quiz-progreso p:last-child")?.textContent;
const campoRespuesta = () => contenedor.querySelector<HTMLInputElement>("input[type=text]")!;
const escribir = (valor: string) => act(async () => {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(campoRespuesta(), valor);
  campoRespuesta().dispatchEvent(new Event("input", { bubbles: true }));
});
// Por pasos: dentro de un solo `act` la pantalla no se actualiza hasta el final y el reloj no llegaría a entregar.
async function pasar(ms: number) {
  for (let i = 0; i < ms; i += 100) await act(async () => { await vi.advanceTimersByTimeAsync(100); });
}
const pendiente = () => {
  let soltar!: () => void;
  const promesa = new Promise<void>((ok) => { soltar = ok; });
  return { promesa, soltar: () => act(async () => { soltar(); await vi.advanceTimersByTimeAsync(0); }) };
};
const avisaAlCerrar = () => !window.dispatchEvent(new Event("beforeunload", { cancelable: true }));

describe("cambio de pregunta al instante", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("con el servidor sin responder cambia ya, y tres toques acaban en un guardado con la posición 3", async () => {
    const s = servidorQuiz();
    const primero = pendiente();
    s.turnos = [primero.promesa];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    expect(numeroPregunta()).toBe("Pregunta 2 de 5");
    await pulsar("Siguiente");
    await pulsar("Siguiente");
    expect(numeroPregunta()).toBe("Pregunta 4 de 5");
    await escribir("cuatro ");
    expect(s.envios).toHaveLength(1);

    // La respuesta tardía del primer guardado no mueve la pantalla ni toca lo escrito después.
    await primero.soltar();
    expect(numeroPregunta()).toBe("Pregunta 4 de 5");
    expect(campoRespuesta().value).toBe("cuatro ");
    await pasar(1_000);
    expect(campoRespuesta().value).toBe("cuatro ");
    expect(s.envios.map((e) => [e.accion, e.posicion])).toEqual([["borrador", 1], ["borrador", 3]]);
    expect(s.envios[1].respuestas).toMatchObject({ p1: { c: "uno" }, p4: { c: "cuatro " } });
    expect(s.maximo).toBe(1);
  });

  it("al recargar se abre en la última pregunta, aunque no se haya respondido nada", async () => {
    servidorQuiz();
    await montar();
    await pulsar("Siguiente");
    await pulsar("Siguiente");
    await pulsar("Anterior");
    await pulsar("Siguiente");
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await montar();
    expect(numeroPregunta()).toBe("Pregunta 3 de 5");
  });

  it("si falla, avisa y reintenta solo con espera creciente, sin pedidos en paralelo, hasta guardar", async () => {
    const s = servidorQuiz();
    s.turnos = ["red", 502, "red"];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    expect(numeroPregunta()).toBe("Pregunta 2 de 5");
    expect(contenedor.textContent).toContain(AVISO);
    expect(avisaAlCerrar()).toBe(true);

    // Lo que se toca o escribe mientras tanto no se salta la espera.
    await pulsar("Siguiente");
    await escribir("tres");
    await pasar(1_900);
    expect(s.envios).toHaveLength(1);
    await pasar(200);
    expect(s.envios).toHaveLength(2);
    await pasar(3_800);
    expect(s.envios).toHaveLength(2);
    await pasar(200);
    expect(s.envios).toHaveLength(3);
    expect(contenedor.textContent).toContain(AVISO);
    await pasar(7_800);
    expect(s.envios).toHaveLength(3);
    await pasar(200);
    expect(s.envios).toHaveLength(4);

    expect(contenedor.textContent).not.toContain(AVISO);
    expect(avisaAlCerrar()).toBe(false);
    expect(s.estado).toMatchObject({ posicion: 2, respuestas: { p1: { c: "uno" }, p3: { c: "tres" } } });
    await pasar(60_000);
    expect(s.envios).toHaveLength(4);
    expect(s.maximo).toBe(1);
  });

  it.each(["Entregar", "Pausar"])("%s espera al guardado en curso, lleva todo y detiene el reintento", async (boton) => {
    const s = servidorQuiz();
    const primero = pendiente();
    s.turnos = [primero.promesa.then(() => { throw new TypeError("Failed to fetch"); })];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await escribir("dos");
    await pulsar(boton);
    if (boton === "Entregar") await pulsar("Confirmar entrega");
    expect(s.envios).toHaveLength(1);
    await primero.soltar();
    await pasar(60_000);
    expect(s.envios.map((e) => e.accion)).toEqual(["borrador", boton === "Entregar" ? "entregar" : "pausar"]);
    expect(s.envios[1]).toMatchObject({ posicion: 1, respuestas: { p1: { c: "uno" }, p2: { c: "dos" } } });
    expect(contenedor.textContent).not.toContain(AVISO);
  });

  it("si Pausar también falla, el reintento sigue", async () => {
    const s = servidorQuiz();
    s.turnos = ["red", "red"];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await pulsar("Pausar");
    await pasar(2_100);
    expect(s.envios.map((e) => e.accion)).toEqual(["borrador", "pausar", "borrador"]);
    expect(s.estado.respuestas.p1.c).toBe("uno");
    expect(contenedor.textContent).not.toContain(AVISO);
  });

  it("un 409 se avisa y no se reintenta", async () => {
    const s = servidorQuiz();
    s.turnos = ["red", 409];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await pasar(60_000);
    expect(s.envios).toHaveLength(2);
    expect(contenedor.textContent).toContain("Error 409.");
    expect(contenedor.textContent).not.toContain(AVISO);
  });

  it.each(["escribir", "Siguiente", "Entregar"])("si se perdió la respuesta de un borrador guardado, «%s» sigue sin avisar ni perder nada", async (paso) => {
    const s = servidorQuiz();
    s.turnos = ["perdida", "red"];
    await montar();
    // Con espacios: el servidor los recorta y aun así es el mismo envío.
    await escribir(" uno ");
    await pulsar("Siguiente");
    expect(contenedor.textContent).toContain(AVISO);
    await escribir("dos");
    if (paso === "Siguiente") await pulsar("Siguiente");
    if (paso === "Entregar") {
      s.turnos = [];
      await pulsar("Entregar");
      await pulsar("Confirmar entrega");
      expect(contenedor.textContent).toContain("Quiz entregado");
    }
    // El segundo envío también falla, pero sin llegar: se compara con todos los perdidos.
    await pasar(10_000);
    expect(s.estado).toMatchObject({ posicion: paso === "Siguiente" ? 2 : 1, entregado: paso === "Entregar",
      respuestas: { p1: { c: "uno" }, p2: { c: "dos" } } });
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    expect(avisaAlCerrar()).toBe(false);
    expect(s.aperturas).toBe(2);
    expect(s.maximo).toBe(1);
  });

  it("lo que se escribe durante la recuperación también se guarda", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await escribir("dos");
    const lento = pendiente();
    const real = globalThis.fetch;
    vi.stubGlobal("fetch", vi.fn(async (ruta: string, opciones: RequestInit) => {
      if (String(opciones.body).includes("abrir")) await lento.promesa;
      return real(ruta, opciones);
    }));
    await pasar(2_100);
    await escribir("dos y más");
    await lento.soltar();
    expect(s.envios).toHaveLength(3);
    expect(s.estado.respuestas.p2.c).toBe("dos y más");
    expect(avisaAlCerrar()).toBe(false);
  });

  it("si se perdió la respuesta de Pausar, muestra la pausa sin repetirla y lo escrito después se guarda al reanudar", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    await montar();
    await pulsar("Pausar");
    expect(contenedor.querySelector("[role=alert]")).not.toBeNull();
    await escribir("después");
    await pasar(1_000);
    expect(contenedor.textContent).toContain("Quiz en pausa");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    expect(s.envios.map((e) => e.accion)).toEqual(["pausar", "borrador"]);
    await pulsar("Reanudar");
    expect(campoRespuesta().value).toBe("después");
    await pasar(1_000);
    expect(s.estado.respuestas.p1.c).toBe("después");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it.each(["Pausar", "Entregar"])("si se perdió la respuesta de %s, pulsarlo otra vez muestra ese estado y no lo repite", async (boton) => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    await montar();
    await pulsar(boton);
    if (boton === "Entregar") await pulsar("Confirmar entrega");
    await pulsar(boton === "Entregar" ? "Confirmar entrega" : boton);
    expect(contenedor.textContent).toContain(boton === "Entregar" ? "Quiz entregado" : "Quiz en pausa");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    await pasar(60_000);
    expect(s.envios).toHaveLength(2);
    expect(s.version).toBe(2);
  });

  it.each([
    ["otra respuesta, sin llegar la nuestra", "red" as const, { posicion: 1, respuestas: { p1: { c: "otra pestaña" } } }],
    ["otra posición, sin llegar la nuestra", "red" as const, { posicion: 4, respuestas: { p1: { c: "uno" } } }],
    ["una pausa, sin llegar la nuestra", "red" as const, { posicion: 1, respuestas: { p1: { c: "uno" } }, finaliza: null }],
    ["otra respuesta, después de la nuestra", "perdida" as const, { respuestas: { p1: { c: "otra pestaña" } } }],
    ["una pausa, después de la nuestra", "perdida" as const, { finaliza: null }],
    ["lo mismo, guardado otra vez después de la nuestra", "perdida" as const, {}],
  ])("un cambio de otra pestaña (%s) tras un fallo de red se avisa y no se pisa", async (_, turno, cambio) => {
    const s = servidorQuiz();
    s.turnos = [turno];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    s.estado = { ...s.estado, ...cambio } as typeof s.estado;
    s.version += 1;
    const ajeno = structuredClone(s.estado);
    await pasar(60_000);
    expect(s.envios).toHaveLength(2);
    expect(s.estado).toEqual(ajeno);
    expect(contenedor.textContent).toContain("Este quiz cambió en otra pestaña.");
    expect(contenedor.textContent).not.toContain(AVISO);
    expect(s.aperturas).toBe(2);
  });

  it.each([["el reintento", 600_000], ["la entrega al vencer el tiempo", 3_000]])("si se perdió la respuesta de «B» y se vuelve a «A», avisa hasta que %s deja «A» en el servidor", async (_, restante) => {
    const s = servidorQuiz(restante);
    await montar();
    await escribir("A");
    await pasar(500);
    s.turnos = restante > 3_000 ? ["perdida"] : ["perdida", "red"];
    await escribir("B");
    await pasar(500);
    await escribir("A");
    await pasar(500);
    expect(s.estado.respuestas.p1.c).toBe("B");
    expect(contenedor.textContent).toContain(AVISO);
    expect(avisaAlCerrar()).toBe(true);
    await pasar(5_000);
    expect(s.estado).toMatchObject({ entregado: restante === 3_000, respuestas: { p1: { c: "A" } } });
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    expect(avisaAlCerrar()).toBe(false);
  });

  it.each([
    [400, "Error 400."], [404, "Error 404."],
    [401, "Tu sesión venció. Vuelve a entrar."], ["login" as const, "Tu sesión venció. Vuelve a entrar."],
  ])("un rechazo definitivo (%s) dice el motivo, no se reintenta y no pierde lo escrito", async (turno, texto) => {
    const s = servidorQuiz();
    s.turnos = [turno];
    await montar();
    await escribir("uno");
    await pasar(60_000);
    expect(s.envios).toHaveLength(1);
    s.turnos = [turno];
    await pulsar("Siguiente");
    await pasar(60_000);
    expect(s.envios).toHaveLength(2);
    expect(numeroPregunta()).toBe("Pregunta 2 de 5");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe(texto);
    expect(contenedor.textContent).not.toContain(AVISO);
    expect(avisaAlCerrar()).toBe(true);
    s.turnos = [];
    await pulsar("Anterior");
    expect(campoRespuesta().value).toBe("uno");
    expect(s.estado.respuestas.p1.c).toBe("uno");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("si la sesión venció, «Entregar» también lo dice", async () => {
    const s = servidorQuiz();
    s.turnos = ["login"];
    await montar();
    await pulsar("Entregar");
    await pulsar("Confirmar entrega");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("Tu sesión venció. Vuelve a entrar.");
  });

  it.each([408, 429])("un %s se reintenta y no cuenta como un envío que pudo guardarse", async (turno) => {
    const s = servidorQuiz();
    s.turnos = [turno, 409];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    expect(contenedor.textContent).toContain(AVISO);
    await pasar(2_100);
    expect(s.envios).toHaveLength(2);
    expect(s.aperturas).toBe(1);
    expect(contenedor.textContent).toContain("Error 409.");
  });

  it("tras un cambio de otra pestaña, el aviso sigue al cambiar de pregunta", async () => {
    const s = servidorQuiz();
    s.turnos = [409];
    await montar();
    await pulsar("Siguiente");
    expect(contenedor.textContent).toContain("Error 409.");
    // De vuelta en la pregunta guardada no hay nada que enviar.
    await pulsar("Anterior");
    expect(s.envios).toHaveLength(1);
    expect(contenedor.textContent).toContain("Error 409.");
  });

  it.each(["cerrar la pestaña", "cambiar de conversación"])("al %s se guarda la posición aunque no se haya respondido nada", async (salida) => {
    const s = servidorQuiz();
    s.turnos = ["red"];
    const guardarAlCerrar = createRef<() => void>();
    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_CINCO, onSalir: vi.fn(), guardarAlCerrar })));
    await pulsar("Siguiente");
    expect(s.estado.posicion).toBe(0);
    await act(async () => {
      if (salida === "cerrar la pestaña") window.dispatchEvent(new Event("pagehide"));
      else guardarAlCerrar.current!();
    });
    expect(s.envios).toHaveLength(2);
    expect(s.estado.posicion).toBe(1);
  });

  it("la letra elegida en una sopa no pasa a la sopa siguiente", async () => {
    const s = servidorQuiz();
    for (const item of [...s.estado.vistas, ...s.estado.secciones.flatMap((x) => x.items as typeof s.estado.vistas)]) {
      Object.assign(item, { formato: "sopa", texto: "GATO\nPERA", campos: [{ id: "0", etiqueta: "Palabras", opciones: [] }] });
    }
    await montar();
    await act(async () => contenedor.querySelector<HTMLButtonElement>(".quiz-sopa button")!.click());
    expect(contenedor.querySelectorAll(".quiz-sopa [aria-pressed=true]")).toHaveLength(1);
    await pulsar("Siguiente");
    expect(contenedor.querySelectorAll(".quiz-sopa button").length).toBeGreaterThan(0);
    expect(contenedor.querySelectorAll(".quiz-sopa [aria-pressed=true]")).toHaveLength(0);
  });

  it("tras una pausa recuperada, salir con algo sin guardar avisa y no lo da por guardado", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    const onSalir = vi.fn();
    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_CINCO, onSalir })));
    await pulsar("Pausar");
    await escribir("después");
    await pasar(1_000);
    expect(contenedor.textContent).toContain("Quiz en pausa");
    expect(avisaAlCerrar()).toBe(true);
    await pulsar("Volver al chat");
    expect(contenedor.textContent).toContain("Hay respuestas sin guardar.");
    await pulsar("Guardar y salir");
    expect(onSalir).not.toHaveBeenCalled();
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("Pulsa «Reanudar» para guardar lo que escribiste.");
    expect(s.envios).toHaveLength(2);
    await pulsar("Reanudar");
    await pasar(1_000);
    expect(s.estado.respuestas.p1.c).toBe("después");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    await pulsar("Volver al chat");
    expect(onSalir).toHaveBeenCalledOnce();
  });

  it("si otra pestaña cambió el quiz durante la pausa recuperada, «Reanudar» muestra lo del servidor", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    await montar();
    await pulsar("Pausar");
    await escribir("después");
    await pasar(1_000);
    s.version += 1;
    s.estado = { ...s.estado, respuestas: { p1: { c: "otra pestaña" } } };
    await pulsar("Reanudar");
    await pasar(1_000);
    expect(campoRespuesta().value).toBe("otra pestaña");
    expect(s.estado.respuestas.p1.c).toBe("otra pestaña");
  });

  it.each([
    ["con texto nuevo", "casa", "casas"],
    ["volviendo a lo de antes", "B", "A"],
  ])("si se pierde la respuesta del último guardado y vence el tiempo %s, entrega lo de la pantalla", async (_, perdido, final) => {
    const s = servidorQuiz(3_000);
    await montar();
    await escribir("A");
    await pasar(500);
    s.turnos = ["perdida"];
    await pasar(1_000);
    await escribir(perdido);
    await pasar(500);
    await escribir(final);
    await pasar(5_000);
    expect(s.envios.map((e) => e.accion)).toEqual(["borrador", "borrador", "entregar", "entregar"]);
    expect(s.estado).toMatchObject({ entregado: true, respuestas: { p1: { c: final } } });
    expect(contenedor.textContent).toContain("Quiz entregado");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("si la recuperación llega pasada la gracia, vale lo guardado y se avisa", async () => {
    const s = servidorQuiz(3_000);
    await montar();
    await pasar(1_500);
    s.turnos = ["perdida", "red"];
    await escribir("casa");
    await pasar(500);
    await escribir("casas");
    await pasar(3_000 + GRACIA_ENTREGA_MS);
    await pulsar("Entregar");
    expect(s.estado).toMatchObject({ entregado: true, respuestas: { p1: { c: "casa" } } });
    expect(contenedor.querySelector("[role=alert]")!.textContent).toContain("cambió en otra pestaña");
  });

  it.each([["en la gracia", 5_000, 1], ["pasada la gracia", GRACIA_ENTREGA_MS + 1, 0]])("abrir un quiz vencido %s, y volver a entrar, lo entrega una sola vez", async (_, tarde, entregas) => {
    const s = servidorQuiz();
    s.estado = { ...s.estado, respuestas: { p1: { c: "uno" } }, finaliza: Date.now() - tarde };
    await montar();
    await pasar(60_000);
    expect(s.envios.map((e) => e.accion)).toEqual(Array(entregas).fill("entregar"));
    expect(contenedor.textContent).toContain("Quiz entregado");
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await montar();
    await pasar(60_000);
    expect(s.envios).toHaveLength(entregas);
    expect(s.aperturas).toBe(2);
    expect(s.version).toBe(2);
    expect(s.estado).toMatchObject({ entregado: true, respuestas: { p1: { c: "uno" } } });
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("si falla la entrega de un quiz abierto en la gracia, no da vueltas y al volver a entrar se entrega", async () => {
    const s = servidorQuiz();
    s.estado = { ...s.estado, finaliza: Date.now() - 1_000 };
    s.turnos = ["red"];
    await montar();
    await pasar(5_000);
    expect(s.envios).toHaveLength(1);
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await montar();
    await pasar(5_000);
    expect(s.envios).toHaveLength(2);
    expect(contenedor.textContent).toContain("Quiz entregado");
  });

  it.each(["pausa recuperada", "pausa normal"])("si se perdió la respuesta de «Reanudar» (%s), pulsarlo otra vez sigue con el reloj del servidor y lo escrito", async (pausa) => {
    const s = servidorQuiz();
    const recuperada = pausa === "pausa recuperada";
    s.turnos = recuperada ? ["perdida"] : [];
    s.reanudarPerdidos = 1;
    await montar();
    await pulsar("Pausar");
    if (recuperada) await escribir("después");
    await pasar(1_000);
    await pulsar("Reanudar");
    expect(contenedor.textContent).toContain("Quiz en pausa");
    await pasar(60_000);
    await pulsar("Reanudar");
    expect(contenedor.querySelector(".quiz-reloj")!.textContent).toBe("09:00");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    await pasar(1_000);
    expect(campoRespuesta().value).toBe(recuperada ? "después" : "");
    expect(s.estado.respuestas.p1?.c ?? "").toBe(recuperada ? "después" : "");
    expect(avisaAlCerrar()).toBe(false);
  });

  it("si otra pestaña reanudó y cambió el quiz, «Reanudar» avisa como antes", async () => {
    const s = servidorQuiz();
    await montar();
    await pulsar("Pausar");
    s.version += 2;
    s.estado = { ...s.estado, respuestas: { p1: { c: "otra pestaña" } }, finaliza: Date.now() + 60_000 };
    await pulsar("Reanudar");
    expect(contenedor.textContent).toContain("Quiz en pausa");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("El quiz no está en pausa.");
  });

  it.each(["Entregar", "Pausar"])("el aviso de «%s» fallido se quita cuando entra un guardado posterior", async (boton) => {
    const s = servidorQuiz();
    s.turnos = [502];
    await montar();
    await pulsar(boton);
    if (boton === "Entregar") await pulsar("Confirmar entrega");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("Error 502.");
    await escribir("uno");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("Error 502.");
    await pasar(1_000);
    expect(s.estado.respuestas.p1.c).toBe("uno");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("si ya no quedan pausas, el motivo no desaparece al guardarse lo recién escrito", async () => {
    const s = servidorQuiz();
    s.turnos = [409];
    await montar();
    await escribir("uno");
    await pulsar("Pausar");
    await pasar(1_000);
    expect(s.estado.respuestas.p1.c).toBe("uno");
    expect(contenedor.querySelector("[role=alert]")!.textContent).toBe("Error 409.");
    await pulsar("Siguiente");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("volver a lo ya guardado mientras se guarda otra cosa también se guarda", async () => {
    const s = servidorQuiz();
    await montar();
    await escribir("A");
    await pasar(500);
    const lento = pendiente();
    s.turnos = [lento.promesa];
    await escribir("B");
    await pasar(500);
    await escribir("A");
    await pasar(1_000);
    await lento.soltar();
    await pasar(1_000);
    expect(s.envios).toHaveLength(3);
    expect(s.estado.respuestas.p1.c).toBe("A");
    expect(avisaAlCerrar()).toBe(false);
  });

  it("lo que se escribe mientras «Guardar y salir» guarda no se pierde al salir", async () => {
    const s = servidorQuiz();
    const lento = pendiente();
    s.turnos = [lento.promesa];
    const onSalir = vi.fn();
    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_CINCO, onSalir })));
    await escribir("uno");
    await pulsar("Volver al chat");
    await pulsar("Guardar y salir");
    await escribir("uno y más");
    await lento.soltar();
    expect(onSalir).not.toHaveBeenCalled();
    await pulsar("Guardar y salir");
    expect(onSalir).toHaveBeenCalledOnce();
    expect(s.estado.respuestas.p1.c).toBe("uno y más");
  });

  it("si la lectura también falla, sigue el reintento con espera hasta guardar", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida"];
    s.lecturasCaidas = 1;
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await escribir("dos");
    await pasar(2_100);
    expect(contenedor.textContent).toContain(AVISO);
    expect(s.envios).toHaveLength(2);
    await pasar(3_700);
    expect(s.envios).toHaveLength(2);
    await pasar(400);
    expect(s.estado.respuestas.p2.c).toBe("dos");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
  });

  it("si al repetir vuelve a cambiar, avisa y no da vueltas", async () => {
    const s = servidorQuiz();
    s.turnos = ["perdida", Promise.resolve(), 409];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await escribir("dos");
    await pasar(60_000);
    expect(s.envios).toHaveLength(3);
    expect(s.aperturas).toBe(2);
    expect(contenedor.textContent).toContain("Error 409.");
  });

  it("al vencer el tiempo entrega todo y no vuelve a reintentar, aunque la entrega falle", async () => {
    const s = servidorQuiz(3_000);
    s.turnos = ["red", "red", 502];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    await pasar(60_000);
    expect(s.envios.map((e) => e.accion)).toEqual(["borrador", "borrador", "entregar"]);
    expect(s.envios[2].respuestas.p1.c).toBe("uno");
    expect(contenedor.textContent).toContain("Error 502.");
    expect(contenedor.textContent).not.toContain(AVISO);
  });

  it.each([["con el reintento programado", false], ["con el guardado en curso", true]])("al salir de la pantalla %s no reintenta", async (_, enCurso) => {
    const s = servidorQuiz();
    const primero = pendiente();
    s.turnos = [primero.promesa.then(() => { throw new TypeError("Failed to fetch"); })];
    await montar();
    await escribir("uno");
    await pulsar("Siguiente");
    if (!enCurso) await primero.soltar();
    await act(async () => raiz.unmount());
    if (enCurso) await primero.soltar();
    raiz = createRoot(contenedor);
    await pasar(60_000);
    expect(s.envios).toHaveLength(1);
  });

  it("«Volver al chat» avisa si hay respuestas sin guardar y «Guardar y salir» no espera al reintento", async () => {
    const s = servidorQuiz();
    s.turnos = ["red"];
    const onSalir = vi.fn();
    await act(async () => raiz.render(h(QuizPractico, { pedido: "", idInicial: ID_CINCO, onSalir })));
    await escribir("uno");
    await pulsar("Siguiente");
    await pulsar("Volver al chat");
    expect(contenedor.textContent).toContain("Hay respuestas sin guardar.");
    await pulsar("Guardar y salir");
    expect(onSalir).toHaveBeenCalledOnce();
    expect(s.estado.respuestas.p1.c).toBe("uno");
  });

  it("si el quiz ya se entregó en otra pantalla, «Siguiente» lo muestra", async () => {
    const s = servidorQuiz();
    await montar();
    vi.stubGlobal("fetch", vi.fn(async () =>
      Response.json(vistaQuiz(ID_CINCO, "Quiz de coma", 5, { ...s.estado, entregado: true, finaliza: null }))));
    await pulsar("Siguiente");
    expect(contenedor.textContent).toContain("Quiz entregado");
  });

  it("el foco sigue en «Siguiente» y, en la última pregunta, pasa a su enunciado", async () => {
    servidorQuiz();
    await montar();
    const siguiente = [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Siguiente")!;
    siguiente.focus();
    for (let i = 0; i < 3; i += 1) await pulsar("Siguiente");
    expect(document.activeElement).toBe(siguiente);
    await pulsar("Siguiente");
    expect(document.activeElement?.textContent).toBe("Pregunta número 5.");
  });
});
