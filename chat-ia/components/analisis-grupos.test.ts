// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  esRespuestaAntigua,
  etiquetaSigla,
  limitesASujeto,
  parsearGrupos,
  serializarGrupos,
  SIGLAS_SINTAXIS,
  sujetoALimites,
  textoTramo,
  type Sujeto,
} from "@/lib/analisis-grupos";
import type { ItemQuiz, ResultadoQuiz } from "@/lib/quiz-practico";
import AnalisisGrupos, { ResultadoGrupos } from "./AnalisisGrupos";
import RespuestaQuiz from "./RespuestaQuiz";

function crearItemSintaxis(texto: string, id = "sint-1"): ItemQuiz {
  const palabras = texto.trim().split(/\s+/);
  const limites = [
    ...Array.from({ length: Math.max(0, palabras.length - 1) }, (_, i) => [`${i + 1} S/P`, `${i + 1} P/S`]).flat(),
    "ST/P",
    "OU – P",
  ];
  const posteriores = Array.from({ length: Math.max(0, palabras.length - 1) }, (_, i) => `${i + 1} S/P`);
  return {
    id,
    tema: "sujeto",
    formato: "sintaxis",
    enunciado: "Analice sintácticamente la oración.",
    texto,
    campos: [
      { id: "limite", etiqueta: "Límite entre sujeto y predicado", opciones: limites },
      { id: "limite2", etiqueta: "Vuelta al predicado", opciones: posteriores },
      ...palabras.map((p, i) => ({ id: String(i), etiqueta: p, opciones: [...SIGLAS_SINTAXIS] })),
    ],
  };
}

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

const clic = (el: Element | null) => act(async () => {
  if (!el) throw new Error("Elemento no encontrado");
  (el as HTMLElement).click();
});

const cambiarSelect = (el: HTMLSelectElement | null, valor: string) => act(async () => {
  if (!el) throw new Error("Select no encontrado");
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(el, valor);
  el.dispatchEvent(new Event("change", { bubbles: true }));
});

const boton = (texto: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === texto) ?? null;

const elegirFuncion = (sigla: string) =>
  cambiarSelect(contenedor.querySelector<HTMLSelectElement>(".ag-menu-funcion select"), sigla);

describe("conversión exacta de formato (ida y vuelta)", () => {
  it("convierte sujeto en los tres lugares, una palabra, tácito y unimembre con ida y vuelta exacta", () => {
    const casos: [Sujeto, number, { limite: string; limite2: string }][] = [
      [{ tipo: "tramo", inicio: 0, fin: 2 }, 7, { limite: "3 S/P", limite2: "" }],
      [{ tipo: "tramo", inicio: 0, fin: 0 }, 4, { limite: "1 S/P", limite2: "" }],
      [{ tipo: "tramo", inicio: 4, fin: 6 }, 7, { limite: "4 P/S", limite2: "" }],
      [{ tipo: "tramo", inicio: 6, fin: 6 }, 7, { limite: "6 P/S", limite2: "" }],
      [{ tipo: "tramo", inicio: 2, fin: 4 }, 7, { limite: "2 P/S", limite2: "5 S/P" }],
      [{ tipo: "tramo", inicio: 3, fin: 3 }, 7, { limite: "3 P/S", limite2: "4 S/P" }],
      [{ tipo: "tacito" }, 7, { limite: "ST/P", limite2: "" }],
      [{ tipo: "unimembre" }, 7, { limite: "OU – P", limite2: "" }],
    ];
    for (const [sujeto, total, esperado] of casos) {
      const limites = sujetoALimites(sujeto, total);
      expect(limites).toEqual(esperado);
      expect(limitesASujeto(limites!.limite, limites!.limite2, total)).toEqual(sujeto);
    }
    // Toda la oración no puede ser sujeto.
    expect(sujetoALimites({ tipo: "tramo", inicio: 0, fin: 3 }, 4)).toBeNull();
  });

  it("serializa y lee grupos en orden exacto e ignora trozos mal escritos sin romperse", () => {
    const grupos = [
      { inicio: 4, fin: 8, sigla: "C" },
      { inicio: 0, fin: 0, sigla: "MD (Ap.)" },
      { inicio: 3, fin: 3, sigla: "N" },
    ];
    const texto = serializarGrupos(grupos);
    expect(texto).toBe("0-0:MD (Ap.);3-3:N;4-8:C");
    expect(parsearGrupos(texto, 9, SIGLAS_SINTAXIS)).toEqual([
      { inicio: 0, fin: 0, sigla: "MD (Ap.)" },
      { inicio: 3, fin: 3, sigla: "N" },
      { inicio: 4, fin: 8, sigla: "C" },
    ]);

    // Trozos basura, invertidos, fuera de rango, sigla inventada y superposición.
    const malEscrito = "basura;5-2:N;0-99:OD;1-2:INVENTADA;0-1:MD;1-2:N;3-4:MI (c.c.)";
    expect(parsearGrupos(malEscrito, 6, SIGLAS_SINTAXIS)).toEqual([
      { inicio: 0, fin: 1, sigla: "MD" },
      { inicio: 3, fin: 4, sigla: "MI (c.c.)" },
    ]);
  });

  it("cita un tramo sin la puntuación que lo cierra y conserva la de dentro", () => {
    const palabras = ["El", "Sr.", "Paz,", "ayer,", "fue", "a", "la", "esquina."];
    expect(textoTramo(palabras, 5, 7)).toBe("a la esquina");
    expect(textoTramo(palabras, 1, 1)).toBe("Sr.");
    expect(textoTramo(palabras, 2, 3)).toBe("Paz, ayer");
  });

  it("detecta respuestas antiguas por palabra sin `grupos`", () => {
    expect(esRespuestaAntigua({})).toBe(false);
    expect(esRespuestaAntigua({ limite: "", limite2: "", "0": "", "1": "" })).toBe(false);
    expect(esRespuestaAntigua({ limite: "2 S/P", limite2: "", grupos: "" })).toBe(false);
    // Borró su última sigla: sigue en la pantalla donde empezó.
    expect(esRespuestaAntigua({ limite: "2 S/P", "0": "", "1": "" })).toBe(true);
    expect(esRespuestaAntigua({ limite: "2 S/P", "0": "MD", grupos: "" })).toBe(false);
    expect(esRespuestaAntigua({ limite: "2 S/P", "0": "MD" })).toBe(true);
  });
});

describe("AnalisisGrupos · interacción completa", () => {
  const ORACION = "Ayer el vecino amable saludó frente a la plaza principal";
  //               0    1  2      3      4      5      6 7  8     9

  async function montarControlado(item: ItemQuiz, inicial: Record<string, string> = {}) {
    let estado = { ...inicial };
    const pintar = () => act(async () => raiz.render(h(AnalisisGrupos, {
      item,
      valores: estado,
      ocupado: false,
      elegir: (id: string, valor: string) => {
        estado = { ...estado, [id]: valor };
      },
    })));
    await pintar();
    return {
      valores: () => estado,
      repintar: pintar,
      palabras: () => [...contenedor.querySelectorAll<HTMLButtonElement>(".ag-oracion button.ag-palabra")],
      aviso: () => contenedor.querySelector("[role='status']")?.textContent ?? "",
    };
  }

  it("marca sujeto al inicio, al final, en el medio, de una palabra, tácito y unimembre, guardando `grupos` aunque esté vacío", async () => {
    const item = crearItemSintaxis(ORACION);
    const ui = await montarControlado(item);

    // 1) Sujeto al inicio (0..3)
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[3]);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "4 S/P", limite2: "", grupos: "" });
    expect(contenedor.textContent).toContain("S/P");

    // 2) Cambiar a sujeto en el medio (1..3)
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic(ui.palabras()[3]); // orden inverso también vale
    await clic(ui.palabras()[1]);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "1 P/S", limite2: "4 S/P", grupos: "" });
    expect([...contenedor.querySelectorAll(".ag-corte")].map((c) => c.textContent)).toEqual(["P/S", "S/P"]);

    // 3) Cambiar a sujeto al final de una sola palabra (9..9: dos toques en la misma)
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic(ui.palabras()[9]);
    await clic(ui.palabras()[9]);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "9 P/S", limite2: "", grupos: "" });

    // 4) Sujeto tácito
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Sujeto tácito")!);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "ST/P", limite2: "", grupos: "" });

    // 5) Oración unimembre
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Oración unimembre")!);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "OU – P", limite2: "", grupos: "" });
  });

  it("arma, cambia y borra grupos de una y varias palabras en cualquier orden, con el menú completo y fijo", async () => {
    const item = crearItemSintaxis(ORACION);
    const ui = await montarControlado(item, { limite: "1 P/S", limite2: "4 S/P", grupos: "" });

    // Armar grupo de una sola palabra: "Ayer" (0..0) → C
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[0]);
    const menuNuevo = contenedor.querySelector<HTMLSelectElement>(".ag-menu-funcion select");
    expect(menuNuevo).not.toBeNull();
    // Menú completo en el mismo orden, con sigla y nombre ("OD · objeto directo").
    const opciones = [...menuNuevo!.options].slice(1);
    expect(opciones.map((o) => o.value)).toEqual([...SIGLAS_SINTAXIS]);
    expect(opciones.find((o) => o.value === "OD")?.textContent).toBe("OD · objeto directo");
    await elegirFuncion("C");
    await ui.repintar();
    expect(ui.valores().grupos).toBe("0-0:C");

    // Armar grupo de varias palabras en orden inverso: "frente a la plaza principal" (9 → 5) → C
    await clic(ui.palabras()[9]);
    await clic(ui.palabras()[5]);
    await elegirFuncion("C");
    await ui.repintar();
    expect(ui.valores().grupos).toBe("0-0:C;5-9:C");

    // Armar grupo en el sujeto: "el vecino" (1..2) → N
    await clic(ui.palabras()[1]);
    await clic(ui.palabras()[2]);
    await elegirFuncion("N");
    await ui.repintar();
    expect(ui.valores().grupos).toBe("0-0:C;1-2:N;5-9:C");

    // Con el menú de "el vecino" abierto, la lista cambia el grupo que nombra y no el de su posición
    const ultimo = contenedor.querySelector<HTMLSelectElement>('select[aria-label="Función de «frente a la plaza principal»"]');
    await cambiarSelect(ultimo, "OD");
    await ui.repintar();
    expect(ui.valores().grupos).toBe("0-0:C;1-2:N;5-9:OD");
    await cambiarSelect(ultimo, "C");
    await ui.repintar();

    // Cambiar en la lista la función del grupo "el vecino" de N a MD; el menú abierto pasa a "saludó", sin función
    await clic(ui.palabras()[4]);
    await clic(ui.palabras()[4]);
    const selectCambio = contenedor.querySelector<HTMLSelectElement>('select[aria-label="Función de «el vecino»"]');
    expect(selectCambio).not.toBeNull();
    expect([...selectCambio!.options].map((o) => o.value)).toEqual([...SIGLAS_SINTAXIS]);
    await cambiarSelect(selectCambio, "MD");
    await ui.repintar();
    expect(ui.valores().grupos).toBe("0-0:C;1-2:MD;5-9:C");

    // Borrar un grupo con un toque
    await clic(contenedor.querySelector('button[aria-label="Quitar grupo «Ayer»"]'));
    await ui.repintar();
    expect(ui.valores().grupos).toBe("1-2:MD;5-9:C");
  });

  it("avisa con role='status' y no pierde nada si un grupo pisa otro o cruza entre sujeto y predicado", async () => {
    const item = crearItemSintaxis(ORACION);
    const ui = await montarControlado(item, { limite: "1 P/S", limite2: "4 S/P", grupos: "5-9:C" });

    // Cruza del predicado (0) al sujeto (2)
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[2]);
    expect(ui.aviso()).toMatch(/sujeto y el predicado/i);
    expect(ui.valores().grupos).toBe("5-9:C");
    expect(contenedor.querySelector(".ag-menu-funcion")).toBeNull();

    // Cruza del sujeto (3) al predicado (4)
    await clic(ui.palabras()[3]);
    await clic(ui.palabras()[4]);
    expect(ui.aviso()).toMatch(/sujeto y el predicado/i);
    expect(ui.valores().grupos).toBe("5-9:C");

    // Pisa el grupo existente 5-9 (intentando 4..6)
    await clic(ui.palabras()[4]);
    await clic(ui.palabras()[6]);
    expect(ui.aviso()).toMatch(/pisa otro/i);
    expect(ui.valores().grupos).toBe("5-9:C");
    expect(contenedor.querySelector(".ag-menu-funcion")).toBeNull();

    // Toda la oración no puede ser sujeto.
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[9]);
    expect(ui.aviso()).toMatch(/toda la oración/i);
    expect(ui.valores().limite).toBe("1 P/S");
  });

  it("entre el primer toque y el segundo no cambia nada encima de la oración, y Cancelar sale debajo", async () => {
    const ui = await montarControlado(crearItemSintaxis(ORACION));
    const cancelar = () => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cancelar");
    for (const fin of [3, 5]) { // primero el sujeto (0 a 3) y después un grupo
      const barra = contenedor.querySelector(".ag-barra")!.innerHTML;
      await clic(ui.palabras()[fin === 3 ? 0 : 4]);
      expect(contenedor.querySelector(".ag-barra")!.innerHTML).toBe(barra);
      const oracion = contenedor.querySelector(".ag-oracion")!;
      expect(oracion.compareDocumentPosition(cancelar()!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      await clic(ui.palabras()[fin]);
      await ui.repintar();
    }
    expect(contenedor.querySelector(".ag-menu-funcion")).not.toBeNull();
  });

  it("une las palabras del grupo, explica los cortes y distingue el error de un aviso de éxito", async () => {
    const ui = await montarControlado(crearItemSintaxis(`${ORACION}.`));
    await clic(ui.palabras()[3]);
    await clic(ui.palabras()[1]);
    await ui.repintar();
    expect(ui.aviso()).toBe("Guardado. Sujeto: «el vecino amable».");
    expect(contenedor.querySelector(".ag-aviso")!.hasAttribute("data-error")).toBe(false);
    expect(contenedor.querySelector(".ag-leyenda")!.textContent)
      .toBe("P/S: termina el predicado y empieza el sujeto.S/P: termina el sujeto y empieza el predicado.");

    await clic(ui.palabras()[7]);
    await clic(ui.palabras()[9]);
    await elegirFuncion("C");
    await ui.repintar();
    expect(ui.aviso()).toContain("«la plaza principal»");
    expect(ui.palabras().slice(6).map((p) => p.dataset.grupo)).toEqual([undefined, "inicio", "medio", "fin"]);

    await clic(ui.palabras()[3]);
    await clic(ui.palabras()[4]);
    expect(ui.aviso()).toMatch(/^No se guardó\. /);
    expect(contenedor.querySelector(".ag-aviso")!.hasAttribute("data-error")).toBe(true);
  });

  it("al cambiar el sujeto conserva los grupos válidos y quita solo los que cruzan el nuevo límite", async () => {
    const item = crearItemSintaxis(ORACION);
    const ui = await montarControlado(item, { limite: "1 P/S", limite2: "4 S/P", grupos: "0-0:C;5-9:C" });
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[6]);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "7 S/P", limite2: "", grupos: "0-0:C" });
    expect(ui.aviso()).toContain("Se quitó 1 grupo que cruzaba el nuevo límite: «frente a la plaza principal».");
  });

  it("avisa en plural si el nuevo sujeto quita varios grupos", async () => {
    const item = crearItemSintaxis(ORACION);
    const ui = await montarControlado(item, { limite: "1 P/S", limite2: "4 S/P", grupos: "1-2:MD;5-9:C" });
    await clic([...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Cambiar sujeto")!);
    await clic(ui.palabras()[2]);
    await clic(ui.palabras()[6]);
    await ui.repintar();
    expect(ui.valores().grupos).toBe("");
    expect(ui.aviso()).toContain("Se quitaron 2 grupos que cruzaban el nuevo límite: «el vecino», «frente a la plaza principal».");
  });

  const menuAbierto = () => contenedor.querySelector<HTMLSelectElement>(".ag-menu-funcion select");
  const enLista = () => [...contenedor.querySelectorAll(".ag-lista-frase")].map((f) => f.textContent);

  it("guarda el grupo al elegir su función y el mismo menú, con el foco, lo sigue cambiando hasta tocar otra palabra", async () => {
    const ui = await montarControlado(crearItemSintaxis(ORACION), { limite: "4 S/P", limite2: "", grupos: "0-0:C" });
    await clic(ui.palabras()[5]);
    await clic(ui.palabras()[9]);
    const menu = menuAbierto()!;
    expect(document.activeElement).toBe(menu);
    expect(boton("Guardar")).toBeNull();
    expect(ui.valores().grupos).toBe("0-0:C");
    for (const [sigla, aviso] of [["N", "Grupo guardado"], ["NP", "Función cambiada"]]) { // las teclas N y P
      await cambiarSelect(menu, sigla);
      await ui.repintar();
      expect(ui.valores().grupos).toBe(`0-0:C;5-9:${sigla}`);
      expect(ui.aviso()).toBe(`${aviso}: «frente a la plaza principal» (${etiquetaSigla(sigla)}).`);
      expect(menuAbierto()).toBe(menu);
      expect(document.activeElement).toBe(menu);
      expect(menu.value).toBe(sigla);
    }
    expect(enLista()).toEqual(["«Ayer»"]);
    expect(contenedor.querySelector(".ag-lista-titulo")!.textContent).toBe("Tus otros grupos (1)");

    // Salir del menú no mueve nada ni le devuelve el foco.
    ui.palabras()[0].focus();
    await ui.repintar();
    expect(menuAbierto()).toBe(menu);
    expect(document.activeElement).toBe(ui.palabras()[0]);

    await clic(ui.palabras()[4]);
    expect(menuAbierto()).toBeNull();
    expect(ui.aviso()).toMatch(/^Inicio del grupo/);
    expect(enLista()).toEqual(["«Ayer»", "«frente a la plaza principal»"]);
    expect(contenedor.querySelector(".ag-lista-titulo")!.textContent).toBe("Tus grupos (2)");
    expect(ui.valores().grupos).toBe("0-0:C;5-9:NP");
  });

  it("quitar el grupo, cambiar el sujeto o Escape con el menú abierto lo cierran sin dejar ni revivir grupos", async () => {
    const ui = await montarControlado(crearItemSintaxis(ORACION), { limite: "4 S/P", limite2: "", grupos: "" });
    const armar = async () => {
      await clic(ui.palabras()[5]);
      await clic(ui.palabras()[9]);
      await elegirFuncion("C");
      await ui.repintar();
      expect(ui.valores().grupos).toBe("5-9:C");
    };

    await armar();
    await clic(contenedor.querySelector('button[aria-label="Quitar grupo «frente a la plaza principal»"]'));
    await ui.repintar();
    expect(ui.valores().grupos).toBe("");
    expect(menuAbierto()).toBeNull();
    expect(contenedor.querySelector(".ag-marcada, .ag-pendiente")).toBeNull();

    await armar();
    await act(async () => { menuAbierto()!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
    expect(menuAbierto()).toBeNull();
    expect(enLista()).toEqual(["«frente a la plaza principal»"]);
    expect(document.activeElement).toBe(ui.palabras()[5]);
    await clic(boton("Quitar"));
    await ui.repintar();

    await armar();
    await clic(boton("Cambiar sujeto"));
    expect(ui.aviso()).toBe("");
    expect(menuAbierto()).toBeNull();
    await clic(ui.palabras()[0]);
    await clic(ui.palabras()[6]);
    await ui.repintar();
    expect(ui.valores()).toEqual({ limite: "7 S/P", limite2: "", grupos: "" });
    expect(menuAbierto()).toBeNull();
    expect(contenedor.querySelector(".ag-marcada, .ag-pendiente")).toBeNull();
  });

  it("avisa qué tramo se descarta si toca otra palabra o cambia el sujeto con el menú abierto", async () => {
    const ui = await montarControlado(crearItemSintaxis(ORACION), { limite: "4 S/P", limite2: "", grupos: "" });
    await clic(ui.palabras()[7]);
    await clic(ui.palabras()[9]);
    await clic(ui.palabras()[4]);
    expect(ui.aviso()).toMatch(/^No se guardó «la plaza principal»: faltaba su función\. Inicio del grupo: «saludó»\./);
    expect(contenedor.querySelector(".ag-menu-funcion")).toBeNull();

    await clic(ui.palabras()[4]);
    await clic(boton("Cambiar sujeto"));
    expect(ui.aviso()).toContain("No se guardó «saludó»: faltaba su función.");
    expect(ui.valores().grupos).toBe("");
  });

  it("el foco pasa a una palabra, sin mover la página, cuando desaparece el control tocado", async () => {
    const enfocar = vi.spyOn(HTMLElement.prototype, "focus");
    const ui = await montarControlado(crearItemSintaxis(ORACION), { limite: "1 P/S", limite2: "4 S/P", grupos: "" });
    const tocar = async (el: HTMLElement | null, esperada: number) => {
      el!.focus();
      await clic(el);
      await ui.repintar();
      expect(document.activeElement).toBe(ui.palabras()[esperada]);
      expect(enfocar).toHaveBeenLastCalledWith({ preventScroll: true });
    };

    await clic(ui.palabras()[9]);
    await clic(ui.palabras()[5]);
    await elegirFuncion("C");
    await ui.repintar();
    await tocar(boton("Quitar"), 5);
    await clic(ui.palabras()[7]);
    await tocar(boton("Cancelar"), 7);
    await clic(ui.palabras()[8]);
    await clic(ui.palabras()[9]);
    await tocar(boton("Cancelar"), 8);
    await tocar(boton("Cambiar sujeto"), 1);
    await tocar(boton("Volver a grupos"), 1);
    await tocar(boton("Cambiar sujeto"), 1);
    await tocar(boton("Sujeto tácito"), 0);
    await tocar(boton("Cambiar sujeto"), 0);
    await tocar(boton("Oración unimembre"), 0);
  });

  it("tolera `grupos` mal escrito y desactiva todo cuando `ocupado` es true", async () => {
    const item = crearItemSintaxis(ORACION);
    const elegir = vi.fn();
    await act(async () => raiz.render(h(AnalisisGrupos, {
      item,
      valores: { limite: "4 S/P", limite2: "", grupos: "esto-no-sirve;99-100:OD;5-9:C" },
      ocupado: true,
      elegir,
    })));
    expect(contenedor.textContent).toContain("frente a la plaza principal");
    const controles = [...contenedor.querySelectorAll<HTMLButtonElement | HTMLSelectElement>("button, select")];
    expect(controles.length).toBeGreaterThan(0);
    expect(controles.every((c) => c.disabled)).toBe(true);
    await clic(controles[0]);
    expect(elegir).not.toHaveBeenCalled();
  });

  it("maneja oraciones de 60 palabras con botones reales y vuelve al mismo estado al recargar", async () => {
    const larga = Array.from({ length: 60 }, (_, i) => `palabra${i + 1}`).join(" ");
    const item = crearItemSintaxis(larga, "larga-60");
    await act(async () => raiz.render(h(AnalisisGrupos, {
      item,
      valores: { limite: "10 S/P", limite2: "", grupos: "0-2:MD;55-59:C" },
      ocupado: false,
      elegir: vi.fn(),
    })));
    expect(contenedor.querySelectorAll(".ag-oracion button.ag-palabra")).toHaveLength(60);
    expect(contenedor.querySelectorAll(".ag-lista-item")).toHaveLength(2);
    expect(contenedor.textContent).toContain("Sujeto: «palabra1 palabra2 palabra3");
  });
});

describe("compatibilidad en RespuestaQuiz", () => {
  const item = crearItemSintaxis("El perro grande ladra fuerte");

  it("muestra la pantalla anterior si la respuesta tiene siglas por palabra y no trae `grupos`", async () => {
    await act(async () => raiz.render(h(RespuestaQuiz, {
      item,
      valores: { limite: "3 S/P", "0": "MD", "1": "N" },
      ocupado: false,
      elegir: vi.fn(),
    })));
    expect(contenedor.querySelector(".quiz-palabras")).not.toBeNull();
    expect(contenedor.querySelector(".ag-raiz")).toBeNull();
  });

  it("una selección a medias no pasa a la pregunta siguiente", async () => {
    const pintar = (pregunta: ItemQuiz) => act(async () => raiz.render(h(RespuestaQuiz, {
      item: pregunta,
      valores: { limite: "3 S/P", limite2: "", grupos: "" },
      ocupado: false,
      elegir: vi.fn(),
    })));
    await pintar(item);
    await clic(contenedor.querySelectorAll(".ag-palabra")[3]);
    expect(contenedor.querySelector(".ag-inicio")).not.toBeNull();
    await pintar(crearItemSintaxis("La niña pequeña canta bien", "sint-2"));
    expect(contenedor.querySelector(".ag-inicio")).toBeNull();
    expect(boton("Cancelar")).toBeNull();
    expect(contenedor.querySelector("[role='status']")!.textContent).toBe("");
  });

  it("muestra la pantalla por grupos en preguntas nuevas o que ya traen `grupos`", async () => {
    await act(async () => raiz.render(h(RespuestaQuiz, {
      item,
      valores: {},
      ocupado: false,
      elegir: vi.fn(),
    })));
    expect(contenedor.querySelector(".ag-raiz")).not.toBeNull();
    expect(contenedor.querySelector(".quiz-palabras")).toBeNull();
  });
});

describe("ResultadoGrupos", () => {
  it("muestra los tres estados (✓, a medias y ✗) y debajo los grupos correctos", async () => {
    const item = crearItemSintaxis("Ayer Juan saludó frente a la plaza");
    const resultado: ResultadoQuiz = {
      id: item.id,
      tema: "sujeto",
      formato: "sintaxis",
      puntos: 0.5,
      maximo: 1,
      tipoError: "Análisis sintáctico",
      fraccion: 0.5,
      mal: ["4-6", "2-2"],
      faltas: [],
      clave: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C;1-1:N;2-2:N;3-6:C" },
      explicacion: "El circunstancial empieza en «frente».",
      grupos: [
        { inicio: 0, fin: 0, sigla: "C", puntos: 1 },
        { inicio: 4, fin: 6, sigla: "C", puntos: 0.5 },
        { inicio: 2, fin: 2, sigla: "OD", puntos: 0 },
        { inicio: 1, fin: 1, sigla: "PO", puntos: -0.5 },
      ],
    };

    await act(async () => raiz.render(h(ResultadoGrupos, {
      item,
      respuesta: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C;1-1:PO;2-2:OD;4-6:C" },
      resultado,
    })));

    const estados = [...contenedor.querySelectorAll(".ag-res-lista .ag-estado")].map((e) => e.textContent);
    expect(estados).toContain("✓ Correcto");
    expect(estados).toContain("~ A medias");
    expect(estados.filter((t) => t === "✗ Incorrecto")).toHaveLength(2);

    expect(contenedor.querySelector<HTMLElement>(".ag-res-linea")!.dataset.estado).toBe("bien"); // la fila del sujeto

    const bloques = contenedor.querySelectorAll(".ag-resultado-bloque");
    expect(bloques).toHaveLength(2);
    expect(bloques[0].textContent).toContain("Tu análisis");
    expect(bloques[1].textContent).toContain("Respuesta correcta");
    expect(bloques[1].textContent).toContain("«frente a la plaza»");
    expect(bloques[1].textContent).toContain(etiquetaSigla("C"));
  });

  it("dice «No se pedía» solo en el grupo marcado; un resultado anterior, sin la marca, sigue en ✗", async () => {
    const item = crearItemSintaxis("Ayer Juan saludó");
    const estados = async (extra: { noPedido?: boolean }) => {
      await act(async () => raiz.render(h(ResultadoGrupos, {
        item,
        respuesta: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C;2-2:N" },
        resultado: {
          id: item.id, tema: "sujeto", formato: "sintaxis", puntos: 1, maximo: 1, tipoError: "Análisis sintáctico",
          fraccion: 1, mal: ["0-0", "2-2"], faltas: [], explicacion: "",
          grupos: [{ inicio: 0, fin: 0, sigla: "C", puntos: 0, ...extra }, { inicio: 2, fin: 2, sigla: "N", puntos: 0 }],
        },
      })));
      return [...contenedor.querySelectorAll(".ag-res-lista .ag-estado")].map((e) => e.textContent);
    };
    expect(await estados({ noPedido: true })).toEqual(["No se pedía", "✗ Incorrecto"]);
    expect(await estados({})).toEqual(["✗ Incorrecto", "✗ Incorrecto"]);
  });

  it("marca ✗ en el sujeto si falla un límite y no da por bueno un grupo que el corrector no calificó", async () => {
    const item = crearItemSintaxis("Ayer Juan saludó");
    for (const mal of ["limite", "limite2"]) {
      await act(async () => raiz.render(h(ResultadoGrupos, {
        item,
        respuesta: { limite: "1 P/S", limite2: "2 S/P", grupos: "0-0:C" },
        resultado: {
          id: item.id, tema: "sujeto", formato: "sintaxis", puntos: 0, maximo: 1, tipoError: "Análisis sintáctico",
          fraccion: 0, mal: [mal], faltas: [], explicacion: "",
        },
      })));
      expect([...contenedor.querySelectorAll(".ag-estado")].map((e) => e.textContent)).toEqual(["✗ Incorrecto"]);
    }
  });
});
