// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PruebaEntrada from "./PruebaEntrada";
import { limpiarDatosLocales } from "@/lib/conversaciones";
import type { EnCurso, EncuestaAbierta, Respuestas, RespuestasEncuesta } from "@/lib/prueba-entrada";

// Preguntas inventadas.
const ID = "00000000-0000-4000-8000-000000000001";
const OTRO = "00000000-0000-4000-8000-000000000002";
const COPIA = `chat-ia:prueba:${ID}`;
const enCurso = (extra: Partial<EnCurso> = {}): EnCurso => ({
  estado: "en_curso", momento: "entrada", id: ID, version: 1, editor: null, paso: 0, pasos: {}, posicion: 0,
  respuestas: { preguntas: {}, parrafo: null },
  forma: {
    instrucciones: "Lee con calma.",
    preguntas: [
      { id: "e01", tipo: "opcion", consigna: "Elige una.", texto: null, opciones: [{ id: "a", texto: "uno" }, { id: "b", texto: "dos" }] },
      { id: "e02", tipo: "texto", consigna: "Reescribe la oración.", texto: "El sol sale.", opciones: null },
    ],
    parrafo: { id: "p1", consigna: "Corrige el párrafo.", texto: "Un parrafo." },
  },
  ...extra,
});
const grados = ["1 · Nunca", "2", "3", "4", "5 · Siempre", "Prefiero no responder"].map((texto, i) => ({ id: "abcdef"[i], texto }));
const encuesta = (extra: Partial<EncuestaAbierta> = {}): EncuestaAbierta => ({
  estado: "encuesta", momento: "entrada", id: ID, version: 1, editor: null, paso: 0, pasos: {}, posicion: 0, respuestas: {},
  encuesta: [
    { id: "h1", parte: "Lectura", tipo: "numero", consigna: "¿Cuántos libros?", opciones: null },
    { id: "h2", parte: "Lectura", tipo: "varias", consigna: "¿Dónde?",
      opciones: [{ id: "a", texto: "casa" }, { id: "b", texto: "bus" }, { id: "c", texto: "En ningún lado", sola: true }] },
    { id: "h3", parte: "Música", tipo: "escala", consigna: "Me gusta la música.", opciones: grados },
    { id: "h4", parte: "Música", tipo: "escala", consigna: "Toco un instrumento.", opciones: grados },
  ],
  ...extra,
});

type Pedido = { accion: string; version: number; editor: string; paso: number; posicion: number; parte: string; respuestas: Respuestas; codigo?: string };
type Contesta = Response | Error | Promise<Response>;
let contenedor: HTMLDivElement;
let raiz: Root;
let inicial: () => Contesta;
let alPedir: (pedido: Pedido) => Contesta;
let pedidos: Pedido[];
let version: number;

const json = (cuerpo: unknown, status = 200) => Response.json(cuerpo, { status });
// Lo que recibe fetch con redirect: "manual" cuando el middleware manda a /login.
const aLogin = () => ({ type: "opaqueredirect", status: 0 }) as Response;
const bien = (p: Pedido) => json(p.accion === "entregar" ? { estado: "entregada" } : { estado: "guardado", version: ++version });

const texto = () => contenedor.textContent ?? "";
const boton = (nombre: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.trim() === nombre);
async function clic(nombre: string) {
  expect(boton(nombre), nombre).toBeDefined();
  await act(async () => boton(nombre)!.click());
}
async function escribir(valor: string, selector = "textarea") {
  const caja = contenedor.querySelector<HTMLTextAreaElement | HTMLInputElement>(selector)!;
  const { set } = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(caja), "value")!;
  await act(async () => {
    set!.call(caja, valor);
    caja.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
const opcion = (nombre: string) => {
  const cual = [...contenedor.querySelectorAll<HTMLInputElement>("input[type=radio], input[type=checkbox]")]
    .find((i) => (i.getAttribute("aria-label") ?? i.labels?.[0].textContent) === nombre);
  expect(cual, nombre).toBeDefined();
  return cual!;
};
const tocar = (nombre: string) => act(async () => opcion(nombre).click());
const pasar = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
async function abrir() {
  await act(async () => raiz.render(h(PruebaEntrada)));
  await pasar(0);
}
async function recargar() {
  await act(async () => raiz.unmount());
  raiz = createRoot(contenedor);
  await abrir();
}
const estado = () => contenedor.querySelector(".prueba-estado")?.textContent;
const guardados = () => pedidos.filter((p) => p.accion === "guardar");
const ultimo = () => pedidos[pedidos.length - 1];

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("scrollTo", vi.fn());
  // jsdom no trae los diálogos del navegador. El foco retenido se comprueba en un navegador real.
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  pedidos = [];
  version = 1;
  inicial = () => json(enCurso());
  alPedir = bien;
  vi.stubGlobal("fetch", vi.fn(async (_ruta: string, opciones: RequestInit) => {
    let respuesta: Contesta;
    if (opciones.method === "POST") {
      const pedido = JSON.parse(String(opciones.body)) as Pedido;
      pedidos.push(pedido);
      respuesta = alPedir(pedido);
    } else {
      respuesta = inicial();
    }
    if (respuesta instanceof Error) throw respuesta;
    return respuesta;
  }));
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("recorrido", () => {
  it("código, instrucciones, preguntas, párrafo, entrega y encuesta aparte", async () => {
    inicial = () => json({ estado: "codigo", momento: "entrada" });
    alPedir = (p) => (p.accion !== "entrar" ? bien(p) : p.codigo === "BIEN" ? json(enCurso()) : json({ error: "Ese código no es." }, 422));
    await abrir();
    expect(texto()).toContain("Prueba de entrada");
    expect(document.activeElement?.id).toBe("codigo");
    await escribir("MAL", "#codigo");
    await clic("Entrar");
    expect(contenedor.querySelector("[role=alert]")?.textContent).toBe("Ese código no es.");
    await escribir("BIEN", "#codigo");
    await clic("Entrar");
    expect(texto()).toContain("Lee con calma.");
    await clic("Empezar");
    expect(texto()).toContain("Pregunta 1 de 2");
    expect(document.activeElement?.textContent).toBe("Elige una.");
    await tocar("dos");
    await clic("Siguiente");
    await escribir("línea uno\nlínea dos ");
    await clic("Siguiente");
    expect(contenedor.querySelector("textarea")?.value).toBe("Un parrafo.");
    await escribir("Un párrafo.");
    await clic("Siguiente");
    await clic("Anterior");
    expect(contenedor.querySelector("textarea")?.value).toBe("Un párrafo.");
    await clic("Siguiente");
    expect(texto()).toContain("Respondiste todo.");
    await clic("Entregar");
    expect(pedidos.some((p) => p.accion === "entregar")).toBe(false);
    await clic("Sí, entregar");
    expect(ultimo()).toMatchObject({ accion: "entregar", parte: "prueba",
      respuestas: { preguntas: { e01: "b", e02: "línea uno\nlínea dos " }, parrafo: "Un párrafo." } });
    expect(localStorage.getItem(COPIA)).toBeNull();
    // La prueba ya está; la encuesta se ofrece aparte.
    expect(document.activeElement?.textContent).toBe("Recibimos tu prueba. Gracias");
    expect(texto()).toMatch(/7 minutos.*descanso y los nervios.*solo el equipo/);
    expect(texto()).not.toMatch(/voluntaria|No quiero/);
    inicial = () => json(encuesta({ version: 9 }));
    await clic("Responder la encuesta");
    await escribir("7", "#habito-h1");
    await tocar("casa");
    await clic("Siguiente");
    await tocar("5 · Siempre");
    await act(async () => contenedor.querySelector<HTMLInputElement>("#habito-h4 > label input")!.click());
    await clic("Siguiente");
    await clic("Entregar");
    await clic("Sí, entregar");
    expect(ultimo()).toMatchObject({ accion: "entregar", parte: "encuesta", respuestas: { h1: "7", h2: ["a"], h3: "e", h4: "f" } });
    expect(contenedor.querySelector("h2")?.textContent).toBe("Recibimos tu prueba. Gracias");
  });

  it("al final no muestra nota ni forma", async () => {
    inicial = () => json({ estado: "terminada", momento: "entrada", forma: "B", nota: 17, puntos: 17 });
    await abrir();
    expect(texto()).toBe("Prueba de entradaRecibimos tu prueba. GraciasYa terminaste. No tienes que hacer nada más.Ir a EDÜKA");
  });

  it.each([["sin tocar", null], ["borrado", " \n "], ["igual al original", "Un parrafo."], ["con un salto de más", "Un parrafo.\n"]])(
    "con algo vacío no hay cómo entregar: lista lo que falta y lleva hasta ahí (párrafo %s)", async (_, parrafo) => {
      inicial = () => json(enCurso({ posicion: 4, respuestas: { preguntas: { e01: "a", e02: " \n " }, parrafo } }));
      await abrir();
      const lista = () => [...contenedor.querySelectorAll(".prueba-faltan button")].map((b) => b.textContent);
      expect(lista()).toEqual(["Pregunta 2", "Párrafo sin corregir"]);
      expect(boton("Entregar")).toBeUndefined();
      await clic("Párrafo sin corregir");
      await escribir("Un párrafo.");
      await clic("Volver a la entrega");
      expect(lista()).toEqual(["Pregunta 2"]);
      expect(boton("Entregar")).toBeUndefined();
      await clic("Pregunta 2");
      expect(texto()).toContain("Pregunta 2 de 2");
      await escribir("Sale el sol.");
      await clic("Volver a la entrega");
      expect(boton("Entregar")).toBeDefined();
      await clic("Anterior");
      expect(boton("Volver a la entrega")).toBeUndefined();
      expect(boton("Siguiente")).toBeDefined();
    });

  it("se puede saltar una pregunta; la opción marcada se cambia con otra y no se desmarca", async () => {
    inicial = () => json(enCurso({ posicion: 1 }));
    await abrir();
    await clic("Siguiente");
    expect(texto()).toContain("Pregunta 2 de 2");
    await clic("Anterior");
    await tocar("uno");
    await tocar("uno");
    expect(opcion("uno").checked).toBe(true);
    await tocar("dos");
    await clic("Siguiente");
    expect(ultimo().respuestas.preguntas).toEqual({ e01: "b" });
  });

  it.each([["la respuesta", 2, "Tu respuesta"], ["el párrafo", 3, "Corrige aquí mismo"]])(
    "la caja de %s baja de línea, crece con el texto y apaga el corrector", async (_, posicion, etiqueta) => {
      inicial = () => json(enCurso({ posicion }));
      await abrir();
      const caja = contenedor.querySelector("textarea")!;
      const enter = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
      await act(async () => { caja.dispatchEvent(enter); });
      expect(enter.defaultPrevented).toBe(false);
      expect(caja.closest("form")).toBeNull();
      expect(["spellcheck", "autocorrect", "autocapitalize", "autocomplete"].map((a) => caja.getAttribute(a)))
        .toEqual(["false", "off", "off", "off"]);
      expect(caja.labels?.[0].textContent).toBe(etiqueta);
      await escribir("una\ndos\ntres");
      expect(caja.parentElement?.dataset.texto).toBe("una\ndos\ntres");
    });

  it("el CSS hace crecer la caja: la copia invisible da el alto y nada lo limita", async () => {
    const css = readFileSync("components/prueba-entrada.css", "utf8");
    const hoja = document.createElement("style");
    hoja.textContent = css;
    contenedor.before(hoja);
    inicial = () => json(enCurso({ posicion: 3 }));
    await abrir();
    const caja = getComputedStyle(contenedor.querySelector("textarea")!);
    const marco = getComputedStyle(contenedor.querySelector(".prueba-crece")!);
    expect([marco.display, marco.height, marco.maxHeight, caja.height, caja.maxHeight]).toEqual(["grid", "auto", "none", "100%", "none"]);
    hoja.remove();
    // jsdom no calcula ::after: se mira la regla.
    const copia = /\.prueba-crece::after \{([^}]*)\}/.exec(css)?.[1];
    expect(copia).toContain("content: attr(data-texto)");
    expect(copia).not.toMatch(/height|display|position/);
    expect(css).toMatch(/\.prueba-crece::after, \.prueba-crece textarea \{ grid-area: 1 \/ 1;[^}]*white-space: pre-wrap/);
  });

  it("cerrada, fuera de la lista y sin conexión tienen su pantalla", async () => {
    inicial = () => new TypeError("sin red");
    await abrir();
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Revisa tu internet");
    inicial = () => new Response("<html>caído</html>", { status: 502 });
    await clic("Intentar otra vez");
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("No es tu internet");
    inicial = () => json({ estado: "cerrada", guardada: false });
    await clic("Intentar otra vez");
    expect(texto()).toContain("La prueba no está abierta");
    expect(texto()).not.toContain("quedó guardado");
    inicial = () => json({ estado: "cerrada", guardada: true });
    await clic("Revisar otra vez");
    expect(texto()).toContain("Lo que avanzaste quedó guardado.");
    inicial = () => json({ estado: "fuera_de_lista", correo: "ana@alum.example" });
    await clic("Revisar otra vez");
    expect(texto()).toContain("Tu correo no está en la lista de la claseAvisa a tu docente. Entraste con ana@alum.example.");
    inicial = () => json({ estado: "codigo", momento: "entrada" });
    await clic("Revisar otra vez");
    expect(contenedor.querySelector("#codigo")).not.toBeNull();
  });
});

describe("encuesta", () => {
  it("tras entregar la prueba se retoma: desde el inicio si no respondió nada, y si no donde quedó", async () => {
    inicial = () => json(encuesta());
    await abrir();
    expect(texto()).toContain("Recibimos tu prueba. Gracias");
    expect([...contenedor.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Responder la encuesta"]);
    inicial = () => json({ error: "x" }, 502);
    await clic("Responder la encuesta");
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("No es tu internet");
    inicial = () => json(encuesta());
    await clic("Responder la encuesta");
    expect(texto()).toContain("Parte 1 de 2");
    inicial = () => json(encuesta({ respuestas: { h1: "3" } }));
    await recargar();
    expect(texto()).toContain("Parte 1 de 2");
    inicial = () => json(encuesta({ posicion: 1, respuestas: { h1: "3", h2: ["a"] } }));
    await recargar();
    expect(texto()).toContain("Parte 2 de 2");
  });

  it("no pasa de parte con algo sin responder: lo marca y lleva ahí", async () => {
    inicial = () => json(encuesta({ respuestas: { h2: ["a"] } }));
    await abrir();
    const marcadas = () => [...contenedor.querySelectorAll(".prueba-habito")].filter((x) => x.textContent?.includes("Falta responder.")).length;
    expect(marcadas()).toBe(0);
    await tocar("casa");
    for (const vez of [1, 2]) {
      await clic("Siguiente");
      expect(texto(), `vez ${vez}`).toContain("Parte 1 de 2");
      expect(marcadas()).toBe(2);
      expect(document.activeElement?.id).toBe("habito-h1");
      boton("Siguiente")!.focus();
    }
    await escribir("21", "#habito-h1");
    expect(marcadas()).toBe(2);
    await escribir("20", "#habito-h1");
    expect(marcadas()).toBe(1);
    await clic("Siguiente");
    expect(document.activeElement?.id).toBe("habito-h2");
    await tocar("bus");
    await clic("Siguiente");
    expect(texto()).toContain("Parte 2 de 2");
    expect(marcadas()).toBe(0);
    await clic("Anterior");
    expect(texto()).toContain("Parte 1 de 2");
  });

  it("va por partes, con el avance a la vista", async () => {
    inicial = () => json(encuesta({ respuestas: { h1: "3", h2: ["a"] } }));
    await abrir();
    expect(texto()).toContain("Parte 1 de 2");
    expect(texto()).not.toContain("Toco un instrumento.");
    const ancho = () => contenedor.querySelector<HTMLElement>(".prueba-barra span")!.style.width;
    const antes = parseFloat(ancho());
    await clic("Siguiente");
    expect(document.activeElement?.textContent).toBe("Música");
    expect(texto()).toContain("Parte 2 de 2");
    expect(parseFloat(ancho())).toBeGreaterThan(antes);
  });

  it("«ninguno» no convive con otra, en los dos sentidos", async () => {
    inicial = () => json(encuesta({ respuestas: { h1: "3" } }));
    await abrir();
    const marcadas = () => ["casa", "bus", "En ningún lado"].filter((n) => opcion(n).checked);
    await tocar("casa");
    await tocar("bus");
    expect(marcadas()).toEqual(["casa", "bus"]);
    await tocar("En ningún lado");
    expect(marcadas()).toEqual(["En ningún lado"]);
    await tocar("bus");
    expect(marcadas()).toEqual(["bus"]);
    await tocar("bus");
    await pasar(3_000);
    expect(ultimo().respuestas).toEqual({ h1: "3" });
  });

  it("el número va del 0 al 20: si no, avisa y no lo guarda", async () => {
    inicial = () => json(encuesta({ respuestas: { h2: ["a"] } }));
    await abrir();
    const casos: [string, string | undefined][] = [["20", "20"], ["21", undefined], ["0", "0"], ["1.5", undefined], ["", undefined], ["7", "7"]];
    for (const [valor, queda] of casos) {
      await escribir(valor, "#habito-h1");
      await pasar(3_000);
      expect((ultimo().respuestas as unknown as RespuestasEncuesta).h1, valor).toBe(queda);
      expect(contenedor.querySelector("[role=alert]") !== null, valor).toBe(valor !== "" && queda === undefined);
    }
  });

  it("en la escala se ve el número y el lector de pantalla dice todo; no se desmarca", async () => {
    inicial = () => json(encuesta({ posicion: 1 }));
    await abrir();
    const fila = contenedor.querySelector("#habito-h3 .prueba-escala")!;
    expect(fila.textContent).toBe("12345");
    expect([...fila.querySelectorAll("input")].map((i) => i.getAttribute("aria-label"))).toEqual(grados.slice(0, 5).map((g) => g.texto));
    await tocar("4");
    await tocar("Prefiero no responder");
    expect(opcion("4").checked).toBe(false);
    await tocar("Prefiero no responder");
    await pasar(3_000);
    expect(ultimo().respuestas).toEqual({ h3: "f" });
  });

  it("«Te falta» lleva a la primera sin responder, y no hay cómo entregar", async () => {
    inicial = () => json(encuesta({ posicion: 2, respuestas: { h1: "15", h2: ["a"], h3: "b" } }));
    await abrir();
    expect(texto()).toContain("Te falta 1 pregunta.");
    expect(boton("Entregar")).toBeUndefined();
    await clic("Ir a la primera sin responder");
    expect(texto()).toContain("Parte 2 de 2");
    expect(document.activeElement?.id).toBe("habito-h4");
  });
});

describe("guardado", () => {
  const escribiendo = async () => {
    inicial = () => json(enCurso({ posicion: 2 }));
    await abrir();
  };

  it("guarda solo, junta lo que se escribe seguido y dice la verdad en cada momento", async () => {
    await escribiendo();
    expect(estado()).toBe("Guardado");
    let soltar = (_: Response) => {};
    alPedir = () => new Promise<Response>((r) => { soltar = r; });
    await escribir("u");
    await escribir("un");
    expect(estado()).toBe("Sin guardar");
    await pasar(3_000);
    expect(guardados().length).toBe(1);
    expect(estado()).toBe("Guardando…");
    await escribir("uno");
    await act(async () => soltar(json({ estado: "guardado", version: 2 })));
    expect(estado()).toBe("Sin guardar");
    alPedir = () => json({ estado: "guardado", version: 3 });
    await pasar(3_000);
    expect(ultimo()).toMatchObject({ version: 2, paso: 2, respuestas: { preguntas: { e02: "uno" } } });
    expect(estado()).toBe("Guardado");
    expect(localStorage.getItem(COPIA)).toBeNull();
    await pasar(60_000);
    expect(guardados().length).toBe(2);
  });

  it("sin conexión lo dice, reintenta solo y se recupera", async () => {
    await escribiendo();
    alPedir = () => new TypeError("sin red");
    await escribir("uno");
    await pasar(3_000);
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("No pudimos guardar lo último");
    expect(estado()).toBe("Sin guardar");
    await pasar(6_000);
    expect(guardados().length).toBe(3);
    await escribir("uno y dos");
    alPedir = bien;
    await act(async () => { window.dispatchEvent(new Event("online")); });
    await pasar(0);
    expect(ultimo().respuestas.preguntas.e02).toBe("uno y dos");
    expect(estado()).toBe("Guardado");
    expect(contenedor.querySelector("[role=alert]")).toBeNull();
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe("Ya se guardó todo.");
  });

  it.each([["la redirección a /login", aLogin], ["un 401", () => json({ error: "x" }, 401)]])(
    "si la sesión vence (%s), lo escrito sigue en pantalla y sobrevive a recargar", async (_, vencida) => {
      await escribiendo();
      alPedir = vencida;
      await escribir("mi respuesta");
      await pasar(3_000);
      expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Tu sesión se cerró");
      expect(contenedor.querySelector<HTMLAnchorElement>("[role=alert] a")?.target).toBe("_blank");
      expect(contenedor.querySelector("textarea")?.value).toBe("mi respuesta");
      const editor = ultimo().editor;
      alPedir = bien;
      await recargar();
      expect(contenedor.querySelector("textarea")?.value).toBe("mi respuesta");
      expect(ultimo().editor).not.toBe(editor);
      expect(ultimo().respuestas.preguntas.e02).toBe("mi respuesta");
      expect(estado()).toBe("Guardado");
    });

  it("una página cualquiera con código 200 no cuenta como guardado", async () => {
    await escribiendo();
    alPedir = () => new Response("<html>portal del wifi</html>", { status: 200 });
    await escribir("uno");
    await pasar(3_000);
    expect(estado()).toBe("Sin guardar");
    expect(localStorage.getItem(COPIA)).toContain("uno");
  });

  it("si otro equipo avanzó, no pisa: el alumno elige", async () => {
    await escribiendo();
    alPedir = () => json({ estado: "conflicto", version: 7, editor: OTRO, paso: 1 }, 409);
    await escribir("lo de aquí");
    await pasar(3_000);
    expect(texto()).toContain("Seguiste en otra pestaña o equipo");
    expect(contenedor.querySelector("textarea")).toBeNull();
    await pasar(60_000);
    expect(guardados().length).toBe(1);

    // Recargar no decide por él.
    alPedir = bien;
    inicial = () => json(enCurso({ posicion: 2, version: 7, editor: OTRO, paso: 1 }));
    await recargar();
    await pasar(60_000);
    expect(texto()).toContain("Seguiste en otra pestaña o equipo");
    expect(guardados().length).toBe(1);
    await clic("Usar lo que tengo aquí");
    expect(ultimo()).toMatchObject({ version: 7, respuestas: { preguntas: { e02: "lo de aquí" } } });
    expect(contenedor.querySelector("textarea")?.value).toBe("lo de aquí");
  });

  it("o se queda con lo del otro equipo", async () => {
    await escribiendo();
    alPedir = () => json({ estado: "conflicto", version: 7, editor: OTRO, paso: 1 }, 409);
    await escribir("lo de aquí");
    await pasar(3_000);
    inicial = () => json(enCurso({ posicion: 2, version: 7, respuestas: { preguntas: { e02: "lo de allá" }, parrafo: null } }));
    alPedir = bien;
    await clic("Usar lo guardado allá");
    const caja = () => contenedor.querySelector("textarea")?.value;
    expect(caja()).toBe("lo de allá");
    expect(localStorage.getItem(COPIA)).toBeNull();
    // Lo de aquí no se perdió, ni al recargar, y las dos versiones se pueden alternar.
    await recargar();
    await clic("Cambiar a la otra versión");
    expect(caja()).toBe("lo de aquí");
    expect(ultimo().respuestas.preguntas.e02).toBe("lo de aquí");
    await clic("Cambiar a la otra versión");
    expect(caja()).toBe("lo de allá");
  });

  it.each([
    ["el guardado que iba en camino al recargar llega tarde", 0, true],
    ["otra pestaña de este navegador guardó algo más", 1, false],
  ])("%s", async (_, despues, sigue) => {
    await escribiendo();
    alPedir = () => new Promise<Response>(() => {});
    await escribir("uno");
    await pasar(3_000);
    const { editor, paso } = ultimo();
    await escribir("uno y dos");
    // Al recargar, el servidor todavía mostraba lo de antes. El guardado viejo entra justo después.
    const primeros = pedidos.length;
    alPedir = (p) => (pedidos.length === primeros + 1 ? json({ estado: "conflicto", version: 2, editor, paso: paso + despues }, 409) : bien(p));
    version = 2;
    await recargar();
    await pasar(100);
    expect(texto().includes("Seguiste en otra pestaña o equipo")).toBe(!sigue);
    if (sigue) {
      expect(ultimo()).toMatchObject({ version: 2, respuestas: { preguntas: { e02: "uno y dos" } } });
      expect(estado()).toBe("Guardado");
    }
  });

  it("reabrir un equipo cuyo avance ya había llegado no pregunta nada, aunque se siguió en otro", async () => {
    await escribiendo();
    // La página se cierra antes de recibir la respuesta.
    alPedir = () => new Promise<Response>(() => {});
    await escribir("uno");
    await act(async () => { window.dispatchEvent(new Event("pagehide")); });
    const { editor, paso } = ultimo();
    const otroSiguio = (pasos: Record<string, number>) => () =>
      json(enCurso({ posicion: 2, version: 3, editor: OTRO, paso: 1, pasos, respuestas: { preguntas: { e02: "uno y más" }, parrafo: null } }));
    const copia = localStorage.getItem(COPIA)!;
    inicial = otroSiguio({ [editor]: paso, [OTRO]: 1 });
    await recargar();
    expect(contenedor.querySelector("textarea")?.value).toBe("uno y más");
    expect(localStorage.getItem(COPIA)).toBeNull();
    // Si no llegó, sí pregunta.
    localStorage.setItem(COPIA, copia);
    inicial = otroSiguio({ [editor]: paso - 1, [OTRO]: 1 });
    await recargar();
    expect(texto()).toContain("Seguiste en otra pestaña o equipo");
  });

  it("lo escrito después del último guardado no se da por llegado", async () => {
    await escribiendo();
    await escribir("uno");
    await pasar(3_000);
    const { editor, paso } = ultimo();
    await escribir("uno y dos");
    inicial = () => json(enCurso({ posicion: 2, version: 2, editor, paso, pasos: { [editor]: paso }, respuestas: { preguntas: { e02: "uno" }, parrafo: null } }));
    await recargar();
    expect(contenedor.querySelector("textarea")?.value).toBe("uno y dos");
    expect(ultimo().respuestas.preguntas.e02).toBe("uno y dos");
  });

  it("al cerrar o bloquear guarda en el acto, y avisa si se va con algo sin guardar", async () => {
    await escribiendo();
    const salir = () => {
      const evento = new Event("beforeunload", { cancelable: true });
      window.dispatchEvent(evento);
      return evento.defaultPrevented;
    };
    expect(salir()).toBe(false);
    await escribir("uno");
    expect(salir()).toBe(true);
    const visible = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
    expect(ultimo().respuestas.preguntas.e02).toBe("uno");
    visible.mockRestore();
    await escribir("dos");
    await act(async () => { window.dispatchEvent(new Event("pagehide")); });
    expect(ultimo().respuestas.preguntas.e02).toBe("dos");
    expect(vi.mocked(fetch).mock.lastCall?.[1]?.keepalive).toBe(true);
    expect(salir()).toBe(false);
  });

  it("cerrar sesión borra la copia de este navegador", async () => {
    await escribiendo();
    await escribir("uno");
    expect(localStorage.getItem(COPIA)).toContain("uno");
    limpiarDatosLocales([localStorage]);
    expect(localStorage.getItem(COPIA)).toBeNull();
  });
});

describe("entrega", () => {
  const listo = { preguntas: { e01: "a", e02: "x" }, parrafo: "Un párrafo." };
  const porEntregar = async () => {
    inicial = () => json(enCurso({ posicion: 4, respuestas: listo }));
    await abrir();
    await clic("Entregar");
  };
  const entregas = () => pedidos.filter((p) => p.accion === "entregar").length;

  it.each<[string, () => Contesta, string]>([
    ["se cae la conexión", () => new TypeError("sin red"), "No pudimos confirmar tu entrega: no la des por hecha"],
    ["el servidor falla", () => json({ error: "x" }, 502), "No pudimos confirmar tu entrega: no la des por hecha"],
    ["la sesión venció", aLogin, "Tu prueba todavía no está entregada: tu sesión se cerró"],
    ["el servidor dice que falta algo", () => json({ estado: "faltan", faltan: ["e02"], error: "x" }, 422), "todavía no está entregada: falta responder algo"],
    ["contesta otra cosa con código 200", () => json({ estado: "guardado", version: 2 }), "No pudimos confirmar tu entrega: no la des por hecha"],
  ])("si %s, no la da por entregada y deja reintentar", async (_, respuesta, motivo) => {
    await porEntregar();
    alPedir = respuesta;
    await clic("Sí, entregar");
    const alerta = contenedor.querySelector("[role=alertdialog] [role=alert]")?.textContent;
    expect(alerta).toContain(motivo);
    expect(texto()).not.toContain("Recibimos tu prueba");
    alPedir = bien;
    await clic("Intentar otra vez");
    expect(texto()).toContain("Recibimos tu prueba. Gracias");
  });

  it("un doble clic manda una sola entrega", async () => {
    await porEntregar();
    let soltar = (_: Response) => {};
    alPedir = () => new Promise<Response>((r) => { soltar = r; });
    const si = boton("Sí, entregar")!;
    await act(async () => { si.click(); si.click(); });
    expect(entregas()).toBe(1);
    expect(texto()).not.toContain("Recibimos tu prueba");
    await act(async () => soltar(json({ estado: "entregada" })));
    expect(texto()).toContain("Recibimos tu prueba. Gracias");
    await pasar(60_000);
    expect(pedidos.length).toBe(1);
  });

  it("si ya se entregó desde otra pestaña, el guardado lo muestra", async () => {
    inicial = () => json(enCurso({ posicion: 2 }));
    await abrir();
    alPedir = () => json({ estado: "entregada" });
    await escribir("tarde");
    await pasar(3_000);
    expect(texto()).toContain("Recibimos tu prueba. Gracias");
    expect(localStorage.getItem(COPIA)).toBeNull();
  });
});
