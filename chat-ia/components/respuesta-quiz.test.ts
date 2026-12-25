// @vitest-environment jsdom

import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { pedidoQuiz, type ItemQuiz } from "@/lib/quiz-practico";
import QuizPractico from "./QuizPractico";
import RespuestaQuiz from "./RespuestaQuiz";

const PYTHON = process.env.PLUMA_PYTHON ?? (process.platform === "win32" ? "python" : "python3");
const MATERIAL = resolve(__dirname, "../../workflow/arquitectura/material");

function correrPython<T>(codigo: string, entrada: unknown): T {
  const salida = execFileSync(PYTHON, ["-c", codigo], {
    input: JSON.stringify(entrada),
    encoding: "utf8",
    env: { ...process.env, PYTHONPATH: MATERIAL },
  });
  return JSON.parse(salida) as T;
}

// Texto inventado de ~1400 letras para comprobar reescritura completa de un párrafo sin copiar material del curso.
const PARRAFO_ORIGINAL = [
  "En los ultimos años los huertos vecinales instalados en terrazas y parques pequeños de la ciudad han dejado de ser una curiosidad pasajera para convertirse en espacios cotidianos de encuentro.",
  "Quienes participan en estas jornadas semanales aprenden a preparar sustrato organico a partir de restos vegetales domesticos, programan turnos sencillos de riego por goteo y registran en cuadernos compartidos que especies resisten mejor la humedad invernal.",
  "Sin embargo cuando el grupo crece sin acuerdos claros aparecen tropiezos frecuentes: algunas camas quedan descuidadas durante los examenes universitarios, faltan herramientas basicas en el almacen comunal y nadie lleva un inventario ordenado de las semillas disponibles.",
  "Para evitar esos desgastes varias juntas barriales organizan comisiones rotativas que publican un calendario visible en la entrada del huerto y reservan media hora cada sabado para evaluar lo cosechado.",
  "Ademas invitan a estudiantes de colegios cercanos a recorrer los almácigos, explicar el ciclo del agua con ejemplos concretos y llevarse esquejes de hierbas aromaticas para cuidar en casa.",
  "Gracias a esa combinacion de organizacion sencilla, constancia semanal y apertura hacia el vecindario estos jardines urbanos demuestran que un terreno reducido puede sostener aprendizajes practicos y vinculos duraderos entre generaciones distintas.",
].join(" ");

const PARRAFO_CORREGIDO = [
  "En los últimos años, los huertos vecinales instalados en terrazas y parques pequeños de la ciudad han dejado de ser una curiosidad pasajera para convertirse en espacios cotidianos de encuentro.",
  "Quienes participan en estas jornadas semanales aprenden a preparar sustrato orgánico a partir de restos vegetales domésticos, programan turnos sencillos de riego por goteo y registran en cuadernos compartidos qué especies resisten mejor la humedad invernal.",
  "Sin embargo, cuando el grupo crece sin acuerdos claros, aparecen tropiezos frecuentes: algunas camas quedan descuidadas durante los exámenes universitarios, faltan herramientas básicas en el almacén comunal y nadie lleva un inventario ordenado de las semillas disponibles.",
  "Para evitar esos desgastes, varias juntas barriales organizan comisiones rotativas que publican un calendario visible en la entrada del huerto y reservan media hora cada sábado para evaluar lo cosechado.",
  "Además, invitan a estudiantes de colegios cercanos a recorrer los almácigos, explicar el ciclo del agua con ejemplos concretos y llevarse esquejes de hierbas aromáticas para cuidar en casa.",
  "Gracias a esa combinación de organización sencilla, constancia semanal y apertura hacia el vecindario, estos jardines urbanos demuestran que un terreno reducido puede sostener aprendizajes prácticos y vínculos duraderos entre generaciones distintas.",
].join(" ");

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
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function escribirRespetandoTope(campo: HTMLInputElement | HTMLTextAreaElement, texto: string) {
  const limite = campo.maxLength > 0 ? campo.maxLength : texto.length;
  const escrito = texto.slice(0, limite);
  const proto = campo instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  return act(async () => {
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(campo, escrito);
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

describe("Campos de párrafo en el quiz", () => {
  it("permite responder entera una pregunta de ~1400 letras y recibe nota completa con el corrector real", async () => {
    expect(PARRAFO_CORREGIDO.length).toBeGreaterThan(1300);
    expect(PARRAFO_CORREGIDO.length).toBeLessThan(1600);

    const preparado = correrPython<{ item: Record<string, unknown>; vista: ItemQuiz }>(
      [
        "import json, sys, ejercicios as e",
        "crudo = json.load(sys.stdin)",
        "item = e.preparar(crudo, 'estructura')",
        "assert item is not None, 'no se pudo preparar el ítem'",
        "print(json.dumps({'item': item, 'vista': e.publico(item)}, ensure_ascii=False))",
      ].join("\n"),
      {
        formato: "texto",
        revision: "exacta",
        enunciado: "Reescriba el siguiente texto corrigiendo tildes y puntuación.",
        texto: PARRAFO_ORIGINAL,
        campos: [{ etiqueta: "Texto reescrito" }],
        soluciones: [{ "0": PARRAFO_CORREGIDO }],
        explicacion: "Se añaden las tildes y comas que faltaban en el párrafo.",
      },
    );

    const valores: Record<string, string> = {};
    const pintar = () => act(async () => raiz.render(h(RespuestaQuiz, {
      item: preparado.vista,
      valores: { ...valores },
      ocupado: false,
      elegir: (id: string, valor: string) => { valores[id] = valor; },
    })));
    await pintar();

    const campo = contenedor.querySelector<HTMLTextAreaElement | HTMLInputElement>(".quiz-campo textarea, .quiz-campo input");
    expect(campo).not.toBeNull();
    expect(campo!.tagName).toBe("TEXTAREA");
    expect(campo!.maxLength).toBe(5000);

    await escribirRespetandoTope(campo!, PARRAFO_CORREGIDO);
    await pintar();
    expect(valores["0"]).toBe(PARRAFO_CORREGIDO);

    // El servidor también acepta el envío con ese largo.
    const validacion = pedidoQuiz.safeParse({
      accion: "entregar",
      id: "00000000-0000-4000-8000-000000000001",
      respuestas: { [preparado.vista.id]: valores },
      posicion: 0,
      version: 1,
    });
    expect(validacion.success).toBe(true);

    // El corrector real califica la respuesta capturada desde el campo con nota completa.
    const resultado = correrPython<{ fraccion: number; mal: string[]; faltas: unknown[] }>(
      [
        "import json, sys, ejercicios as e",
        "data = json.load(sys.stdin)",
        "print(json.dumps(e.comparar(data['item'], data['respuesta']), ensure_ascii=False))",
      ].join("\n"),
      { item: preparado.item, respuesta: valores },
    );
    expect(resultado.fraccion).toBe(1);
    expect(resultado.mal).toEqual([]);
    expect(resultado.faltas).toEqual([]);
  });

  it("decide el tipo de campo por el formato o largo del texto, no por el id", async () => {
    const pintar = (item: ItemQuiz) => act(async () => raiz.render(h(RespuestaQuiz, {
      item, valores: {}, ocupado: false, elegir: vi.fn(),
    })));

    // Respuesta corta (una oración): sigue siendo <input> de 800 letras.
    await pintar({
      id: "cualquiera-corto",
      tema: "acentuacion",
      formato: "texto",
      enunciado: "Escriba la palabra con la tilde correcta.",
      texto: "El arbol del patio dio frutos.",
      campos: [{ id: "0", etiqueta: "Palabra corregida", opciones: [] }],
    });
    const corto = contenedor.querySelector<HTMLInputElement>(".quiz-campo input");
    expect(corto).not.toBeNull();
    expect(corto!.maxLength).toBe(800);
    expect(contenedor.querySelector(".quiz-campo textarea")).toBeNull();

    // Párrafo largo con otro id cualquiera y formato normativa de un solo campo: usa <textarea> de 5000.
    await pintar({
      id: "id-inventado-999",
      tema: "repaso",
      formato: "normativa",
      enunciado: "Reescriba el pasaje sin errores.",
      texto: PARRAFO_ORIGINAL,
      campos: [{ id: "0", etiqueta: "Respuesta 1", opciones: [] }],
    });
    const largo = contenedor.querySelector<HTMLTextAreaElement>(".quiz-campo textarea");
    expect(largo).not.toBeNull();
    expect(largo!.maxLength).toBe(5000);

    // Lista separada por comas y conjunciones sobre texto largo siguen siendo <input>.
    await pintar({
      id: "lista-larga",
      tema: "sustantivo",
      formato: "texto",
      enunciado: "Escriba los sustantivos del texto.",
      texto: PARRAFO_ORIGINAL,
      campos: [{ id: "0", etiqueta: "Sustantivos (sepáralos con comas)", opciones: [] }],
    });
    expect(contenedor.querySelector(".quiz-campo input")).not.toBeNull();
    expect(contenedor.querySelector(".quiz-campo textarea")).toBeNull();

    await pintar({
      id: "conj-larga",
      tema: "nexos",
      formato: "conjunciones",
      enunciado: "Complete los conectores.",
      texto: PARRAFO_ORIGINAL,
      campos: [{ id: "0", etiqueta: "Espacio 1", opciones: [] }],
    });
    expect(contenedor.querySelector(".quiz-campo input")).not.toBeNull();
    expect(contenedor.querySelector(".quiz-campo textarea")).toBeNull();

    // Varios pares cortos en normativa sobre un texto largo (>= 280 letras) siguen siendo <input>.
    const textoNormativa = [
      "1. Las corredoras llegaron medias cansadas a la meta después de cruzar el puente antiguo del parque municipal.",
      "2. El taller de redacción empezó recien cuando todos los participantes ocuparon sus asientos cerca del escenario principal.",
      "3. Habían bastantes asistentes esperando las indicaciones iniciales sobre el uso correcto de los signos de puntuación.",
    ].join(" ");
    expect(textoNormativa.length).toBeGreaterThanOrEqual(280);
    await pintar({
      id: "norm-pares",
      tema: "adverbio",
      formato: "normativa",
      enunciado: "Ubique cada error y su corrección.",
      texto: textoNormativa,
      campos: [
        { id: "0", etiqueta: "Error 1", opciones: [] },
        { id: "1", etiqueta: "Corrección 1", opciones: [] },
        { id: "2", etiqueta: "Error 2", opciones: [] },
        { id: "3", etiqueta: "Corrección 2", opciones: [] },
        { id: "4", etiqueta: "Error 3", opciones: [] },
        { id: "5", etiqueta: "Corrección 3", opciones: [] },
      ],
    });
    expect(contenedor.querySelectorAll(".quiz-campo input")).toHaveLength(6);
    expect(contenedor.querySelector(".quiz-campo textarea")).toBeNull();

    // Redacción siempre usa <textarea> de 5000 letras.
    await pintar({
      id: "red-1",
      tema: "estructura",
      formato: "redaccion",
      enunciado: "Redacte un párrafo analizante.",
      texto: "",
      campos: [{ id: "respuesta", etiqueta: "Tu redacción", opciones: [] }],
    });
    expect(contenedor.querySelector<HTMLTextAreaElement>(".quiz-campo textarea")?.maxLength).toBe(5000);
  });
});

describe("Aviso del simulacro", () => {
  it("no afirma que las preguntas sean cerradas cuando el simulacro trae ejercicios de escribir", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ intentos: [], proxima: "practica-1" })));
    await act(async () => raiz.render(h(QuizPractico, { pedido: "PC1", onSalir: vi.fn() })));
    expect(contenedor.textContent).toContain(
      "Por ahora no incluye redacción ni análisis sintáctico: en este simulacro, esos puntos se reparten entre las demás preguntas.",
    );
    expect(contenedor.textContent).not.toMatch(/preguntas cerradas/i);
  });
});
