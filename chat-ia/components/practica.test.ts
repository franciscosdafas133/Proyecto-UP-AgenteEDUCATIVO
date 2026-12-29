// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import Practica, { SelectorTema } from "./Practica";
import { TEMAS } from "@/lib/temas";
import type { Vista } from "@/lib/practica";

// TASK-61: salir sin frustrarse, retomar o empezar otra, y la escalera nueva.
let contenedor: HTMLDivElement;
let raiz: Root;
const vistos: Element[] = [];
// jsdom no lo trae: se anota qué se puso a la vista.
Element.prototype.scrollIntoView = function (this: Element) { vistos.push(this); };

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

async function escribir(texto: string) {
  const caja = contenedor.querySelector("textarea")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, texto);
    caja.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

const cajaDeTexto = () => contenedor.querySelector("textarea")?.value;
const responde = (vistaNueva: Vista) => respuesta({ practicaId: "p1", version: 4, vista: vistaNueva });

it("lo escrito sigue en la caja, junto al comentario se ve la respuesta evaluada y el comentario queda a la vista", async () => {
  const { fetch } = await abrir(vista(), false);
  const caja = contenedor.querySelector("textarea")!;
  caja.focus();
  let anterior: Element | null = null;
  // Mismo ejercicio y mismo nivel de ayuda: antes no se movía la pantalla. El último comentario se repite.
  for (const comentario of ["Todavía no. ¿Con qué concuerda el verbo?", ...Array(2).fill("No pude revisar tu respuesta. Envíala otra vez.")]) {
    vistos.length = 0;
    await escribir("los fines de semana");
    fetch.mockResolvedValueOnce(responde(vista({ mensajes: [{ tipo: "sigue", texto: comentario }] })));
    await act(async () => { caja.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true })); });
    expect(cajaDeTexto()).toBe("los fines de semana");
    const mensajes = contenedor.querySelector(".practica-mensajes")!;
    expect(mensajes.textContent).toBe(`Tu respuesta: los fines de semana${comentario}`);
    expect(vistos).toEqual([mensajes]);
    // El foco sigue en la caja y el comentario es un nodo nuevo: aria-live lo anuncia, una vez, aunque se repita.
    expect(document.activeElement).toBe(caja);
    const nodo = mensajes.querySelector(".practica-msg");
    expect(nodo).not.toBe(anterior);
    anterior = nodo;
  }
  // Corregir sin reescribir: lo evaluado no cambia mientras edita.
  await escribir("buenos amigos");
  expect(contenedor.querySelector(".practica-evaluada")?.textContent).toBe("Tu respuesta: los fines de semana");
  // Pedir ayuda conserva lo escrito; ese comentario ya no es sobre su respuesta.
  fetch.mockResolvedValueOnce(responde(vista({ nivel: 1, mensajes: [{ tipo: "ayuda", texto: "Ayuda 1 de 4" }] })));
  await clic("Pedir ayuda");
  expect(cajaDeTexto()).toBe("buenos amigos");
  expect(contenedor.querySelector(".practica-evaluada")).toBeNull();
});

it("al terminar el ejercicio la caja desaparece y el foco pasa a la pregunta", async () => {
  const { fetch } = await abrir(vista(), false);
  await escribir("buenos amigos");
  contenedor.querySelector("textarea")!.focus();
  vistos.length = 0;
  fetch.mockResolvedValueOnce(responde(vista({ acciones: ["siguiente"], mensajes: [{ tipo: "ok", texto: "Correcto." }] })));
  await clic("Responder");
  expect(contenedor.querySelector("textarea")).toBeNull();
  expect(vistos.at(-1)).toBe(contenedor.querySelector(".practica-mensajes"));
  expect(document.activeElement).toBe(contenedor.querySelector("#practica-pregunta"));
});

it("si el envío falla no se pierde lo escrito, y la caja se vacía solo al pasar a otra pregunta", async () => {
  const { fetch } = await abrir(vista(), false);
  await escribir("buenos amigos");
  fetch.mockResolvedValueOnce(new Response(JSON.stringify({ error: "Falló" }), { status: 502 }));
  await clic("Responder");
  expect(contenedor.textContent).toContain("Falló");
  expect(cajaDeTexto()).toBe("buenos amigos");
  fetch.mockResolvedValueOnce(responde(vista({ acciones: ["siguiente"], mensajes: [{ tipo: "ok", texto: "Correcto." }] })));
  await clic("Responder");
  expect(contenedor.querySelector(".practica-evaluada")?.textContent).toBe("Tu respuesta: buenos amigos");
  fetch.mockResolvedValueOnce(responde(vista({ caso: 3, pregunta: "¿Y en esta?" })));
  await clic("Siguiente ejercicio");
  expect(cajaDeTexto()).toBe("");
  expect(contenedor.querySelector(".practica-evaluada")).toBeNull();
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

it("con el ejercicio resuelto oculta la escalera de pistas y cambia el texto del botón si no quedan ejercicios", async () => {
  // Caso 2 de 3 resuelto: ya no muestra el camino de pistas y ofrece «Siguiente ejercicio».
  await abrir(vista({ caso: 2, total: 3, nivel: 2, acciones: ["siguiente", "parecido"], mensajes: [{ tipo: "ok", texto: "Correcto." }] }), false);
  expect(contenedor.querySelector(".practica-ayuda")).toBeNull();
  expect(botones()).toEqual(expect.arrayContaining(["Siguiente ejercicio", "Probar otro parecido", "Volver al chat"]));

  // Último ejercicio (caso 3 de 3) resuelto: no dice «Siguiente ejercicio» porque pasa al cierre.
  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  const { fetch: fetchUltimo } = await abrir(
    vista({ caso: 3, total: 3, acciones: ["siguiente", "parecido"], mensajes: [{ tipo: "ok", texto: "Correcto." }] }),
    false,
  );
  expect(contenedor.querySelector(".practica-ayuda")).toBeNull();
  expect(botones()).not.toContain("Siguiente ejercicio");
  expect(botones()).toContain("Ir al cierre");
  fetchUltimo.mockResolvedValueOnce(responde(vista({ fase: "cierre", caso: 3, total: 3, acciones: ["responder", "repasar"] })));
  await clic("Ir al cierre");
  expect(JSON.parse(fetchUltimo.mock.calls.at(-1)![1].body)).toMatchObject({ accion: "siguiente", practicaId: "p1" });

  // Cierre resuelto: no dice «Siguiente ejercicio» porque termina la práctica.
  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  const { fetch: fetchCierre } = await abrir(
    vista({ fase: "cierre", caso: 3, total: 3, acciones: ["siguiente"], mensajes: [{ tipo: "ok", texto: "Correcto." }] }),
    false,
  );
  expect(botones()).not.toContain("Siguiente ejercicio");
  expect(botones()).toContain("Terminar práctica");
  fetchCierre.mockResolvedValueOnce(responde(vista({ fase: "fin", caso: 3, total: 3, acciones: [] })));
  await clic("Terminar práctica");
  expect(JSON.parse(fetchCierre.mock.calls.at(-1)![1].body)).toMatchObject({ accion: "siguiente", practicaId: "p1" });

  // Resuelto tras ver la respuesta del material: oculta la escalera pero conserva la respuesta del material.
  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  await abrir(
    vista({
      caso: 2, total: 3, nivel: 4,
      ayuda: { nivel: 4, tipo: "respuesta", texto: "Las novelas concuerdan con el verbo.", pagina: 40 },
      acciones: ["siguiente"],
      mensajes: [{ tipo: "ok", texto: "Buena analogía." }],
    }),
    false,
  );
  expect(contenedor.querySelector(".practica-escalera-bloque")).toBeNull();
  expect(contenedor.textContent).toContain("Las novelas concuerdan con el verbo.");
  expect(contenedor.textContent).toContain("La respuesta, p. 36");

  // Resuelto tras una ayuda de otro tipo: esa ya no hace falta y se va con la escalera.
  for (const ayuda of [{ nivel: 2, tipo: "pista", texto: "Fíjate en el verbo." }, { nivel: 3, tipo: "hueco", texto: "El verbo es ____." }] as const) {
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await abrir(vista({ caso: 2, total: 3, nivel: ayuda.nivel, ayuda, acciones: ["siguiente"], mensajes: [{ tipo: "ok", texto: "Correcto." }] }), false);
    expect(contenedor.querySelector(".practica-ayuda")).toBeNull();
    expect(contenedor.textContent).not.toContain(ayuda.texto);
  }
});

it("cuida el foco del título, el corte por líneas de la respuesta evaluada y el contraste de las etiquetas", () => {
  const css = readFileSync(resolve(__dirname, "practica.css"), "utf8");
  // El foco del título no aparece al abrir con clic y deja aire sobre el borde si entra con teclado.
  expect(css).toMatch(/\.practica-cab h2\s*\{[^}]*margin-top:\s*0\.[3-9]rem;/);
  expect(css).toMatch(/\.practica-cab h2:focus\s*\{\s*outline:\s*none;\s*\}/);
  expect(css).toMatch(/\.practica-cab h2:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--pluma-accent\);/);

  // La respuesta evaluada usa un múltiplo exacto de líneas (6em / 4lh con line-height: 1.5) y avisa si continúa.
  expect(css).toMatch(/\.practica-evaluada\s*\{[^}]*max-height:\s*6em;\s*max-height:\s*4lh;[^}]*line-height:\s*1\.5;/);
  expect(css).toMatch(/\.practica-evaluada\s*\{[^}]*no-repeat local,[\s\S]*?no-repeat scroll;/);

  // Contraste WCAG >= 4.5 en las etiquetas de estado con texto blanco.
  const luminancia = (hex: string) => {
    const canal = (i: number) => {
      const c = parseInt(hex.slice(i, i + 2), 16) / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * canal(1) + 0.7152 * canal(3) + 0.0722 * canal(5);
  };
  const contraste = (fondo: string) => (1 + 0.05) / (luminancia(fondo) + 0.05);

  const verde = css.match(/\.practica-etiqueta\[data-estado="comprobada"\]\s*\{[^}]*background:\s*(#[0-9a-f]{6})/i)?.[1];
  const ambar = css.match(/\.practica-etiqueta\[data-estado="con_material"\][^{]*\{[^}]*background:\s*(#[0-9a-f]{6})/i)?.[1];
  expect(verde).toBeTruthy();
  expect(ambar).toBeTruthy();
  expect(contraste(verde!)).toBeGreaterThanOrEqual(4.5);
  expect(contraste(ambar!)).toBeGreaterThanOrEqual(4.5);
});

it.each([
  ["teclado físico", false, {}, true],
  ["celular", true, {}, false],
  ["Mayús + Enter", false, { shiftKey: true }, false],
  ["texto en composición", false, { isComposing: true }, false],
])("Enter en la respuesta: %s", async (_caso, tactil, tecla, envia) => {
  vi.stubGlobal("matchMedia", (consulta: string) => ({ matches: tactil && consulta === "(pointer: coarse)" }));
  const { fetch } = await abrir(vista(), false);
  const caja = contenedor.querySelector<HTMLTextAreaElement>("#practica-texto")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, "Ana canta");
    caja.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const antes = fetch.mock.calls.length;
  fetch.mockImplementation(async () => respuesta({ practicaId: "p1", version: 4, vista: vista() }));
  const enter = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...tecla });
  await act(async () => { caja.dispatchEvent(enter); });
  expect(enter.defaultPrevented).toBe(envia);
  expect(fetch.mock.calls.length - antes).toBe(envia ? 1 : 0);
});

it.each<[string, string | undefined, string[]]>([
  ["con algo visto", "2027-01-12", [
    "H2 ¿Qué tema quieres practicar?",
    "H3 Visto en clase", "H4 Texto", "H4 Ortografía", "H4 Gramática",
    "H3 Más adelante", "H4 Texto", "H4 Gramática", "H4 Puntuación", "H4 Sintaxis", "H4 Repaso",
  ]],
  ["sin fecha", undefined, [
    "H2 ¿Qué tema quieres practicar?",
    "H3 Texto", "H3 Ortografía", "H3 Gramática", "H3 Puntuación", "H3 Sintaxis", "H3 Repaso",
  ]],
])("al elegir tema %s, los títulos van en orden y todos se pueden practicar", async (_caso, fecha, titulos) => {
  const onElegir = vi.fn();
  await act(async () => raiz.render(h(SelectorTema, { fecha, onElegir, onCerrar: () => {} })));
  expect([...contenedor.querySelectorAll("h1, h2, h3, h4")].map((t) => `${t.tagName} ${t.textContent}`)).toEqual(titulos);
  expect(contenedor.querySelectorAll(".practica-temas button")).toHaveLength(TEMAS.length);
  await clic("Voz pasiva");
  expect(onElegir.mock.calls[0][0].id).toBe("voz-pasiva");
});
