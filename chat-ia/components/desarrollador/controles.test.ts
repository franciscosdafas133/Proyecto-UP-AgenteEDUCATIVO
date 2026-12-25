// @vitest-environment jsdom

import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Marca } from "@/lib/desarrollador";
import { Actualizar } from "./Actualizar";
import { Alumnos } from "./Alumnos";
import { Marcar } from "./Marcar";
import { Revisar } from "./Revisar";

const refresh = vi.fn();
const push = vi.fn();
const router = { refresh, push };
const marcarMock = vi.fn<(datos: FormData) => Promise<{ ok: boolean; actual?: Marca | null }>>();
const validarMock = vi.fn<(datos: FormData) => Promise<{ ok: boolean }>>();

vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/app/desarrollador/acciones", () => ({
  marcar: (datos: FormData) => marcarMock(datos),
  validarEtiqueta: (datos: FormData) => validarMock(datos),
}));

const TURNO = "00000000-0000-4000-8000-000000000002";
let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  refresh.mockReset();
  push.mockReset();
  marcarMock.mockReset();
  validarMock.mockReset();
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

const boton = (texto: string) =>
  [...contenedor.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent?.trim() === texto)!;
const titulo = () => contenedor.querySelector("summary")?.textContent;
const elegirCausa = (valor: string) => act(async () => {
  const lista = contenedor.querySelector("select")!;
  lista.value = valor;
  lista.dispatchEvent(new Event("change", { bubbles: true }));
});
const escribir = (texto: string, campo: "textarea" | "input" = "textarea") => act(async () => {
  const caja = contenedor.querySelector<HTMLTextAreaElement | HTMLInputElement>(campo)!;
  Object.getOwnPropertyDescriptor(Object.getPrototypeOf(caja), "value")!.set!.call(caja, texto);
  caja.dispatchEvent(new Event("input", { bubbles: true }));
});
const nota = () => contenedor.querySelector("textarea")?.value;
const sinGuardar = () => document.querySelector("[data-sin-guardar]") !== null;
const aviso = () => contenedor.querySelector("[role=status]")?.textContent ?? "";

describe("Marcar", () => {
  it("cambia de «Guardando…» a «Guardado.» sin otra interacción al resolverse", async () => {
    let resolver!: (valor: { ok: boolean }) => void;
    marcarMock.mockReturnValueOnce(new Promise((r) => { resolver = r; }));

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: null })));
    await act(async () => { boton("Guardar").click(); });

    expect(aviso()).toBe("Guardando…");
    expect(boton("Guardar").disabled).toBe(true);

    await act(async () => resolver({ ok: true }));

    expect(aviso()).toBe("Guardado.");
    expect(boton("Guardar").disabled).toBe(false);
  });

  it.each([
    ["devuelve ok: false", () => Promise.resolve({ ok: false })],
    ["falla la red", () => Promise.reject(new Error("sin red"))],
  ])("si %s, sale de «Guardando…», muestra error y conserva la nota", async (_, fallo) => {
    marcarMock.mockImplementationOnce(fallo);

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "Revisar p. 81", resuelta: false } })));
    await act(async () => { boton("Guardar").click(); });

    expect(aviso()).toBe("No se pudo guardar. Intenta de nuevo.");
    expect(boton("Guardar").disabled).toBe(false);
    expect(contenedor.querySelector("textarea")?.value).toBe("Revisar p. 81");
  });

  it("al quitar la marca avisa y limpia la nota y la casilla", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "Nota", resuelta: true } })));
    await act(async () => { boton("Quitar la marca").click(); });

    expect(aviso()).toBe("Marca quitada.");
    expect(contenedor.querySelector("textarea")?.value).toBe("");
    expect(contenedor.querySelector<HTMLInputElement>("input[type=checkbox]")?.checked).toBe(false);
    expect(titulo()).toBe("Marcar por corregir");
    expect(boton("Quitar la marca")).toBeUndefined();
  });

  // En estas pruebas no se vuelve a pintar con datos del servidor: la página nueva puede no llegar.
  it("el título cambia al guardar otra causa, no al elegirla", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "", resuelta: false } })));
    await elegirCausa("tutor");
    expect(titulo()).toBe("Por corregir: Búsqueda en el manual");

    await act(async () => { boton("Guardar").click(); });
    expect(titulo()).toBe("Por corregir: Instrucciones del tutor");
  });

  it("al marcar por primera vez aparecen el título y «Quitar la marca»", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: null })));
    expect(boton("Quitar la marca")).toBeUndefined();
    await act(async () => { boton("Guardar").click(); });

    expect(titulo()).toBe("Por corregir: Instrucciones del tutor");
    expect(boton("Quitar la marca")).toBeDefined();
  });

  it.each(["Guardar", "Quitar la marca"])("si falla «%s», el título y el botón siguen como estaban", async (accion) => {
    marcarMock.mockResolvedValueOnce({ ok: false });

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "", resuelta: false } })));
    await elegirCausa("tutor");
    await act(async () => { boton(accion).click(); });

    expect(titulo()).toBe("Por corregir: Búsqueda en el manual");
    expect(boton("Quitar la marca")).toBeDefined();
  });

  it("la página anterior no pisa lo guardado, y una marca distinta del servidor sí", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });
    const pintar = (causa: string) =>
      act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa, nota: "", resuelta: false } })));

    await pintar("manual");
    await elegirCausa("tutor");
    await act(async () => { boton("Guardar").click(); });
    await pintar("manual");
    expect(titulo()).toBe("Por corregir: Instrucciones del tutor");

    await pintar("pantalla");
    expect(titulo()).toBe("Por corregir: Pantalla");
  });

  const manual = { causa: "manual", nota: "La primera", resuelta: false };
  const ajena = { causa: "banco", nota: "La de otra persona", resuelta: true };
  const pintar = (marca: Marca | null) => act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca, conNota: true })));

  it("«Guardado.» desaparece al volver a editar", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });
    await pintar(manual);
    await escribir("Otra nota");
    expect(sinGuardar()).toBe(true);
    await act(async () => { boton("Guardar").click(); });
    expect([aviso(), sinGuardar()]).toEqual(["Guardado.", false]);
    await escribir("Otra nota más");
    expect([aviso(), sinGuardar()]).toEqual(["", true]);
  });

  it("la «Nota:» de la tarjeta sigue lo último guardado, no lo que se escribe", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true }).mockResolvedValueOnce({ ok: true });
    await pintar(manual);
    await escribir(" Otra nota ");
    expect(contenedor.querySelector("p")?.textContent).toBe("Nota: La primera");
    await act(async () => { boton("Guardar").click(); });
    expect(contenedor.querySelector("p")?.textContent).toBe("Nota: Otra nota");
    await act(async () => { boton("Quitar la marca").click(); });
    expect(contenedor.querySelector("p")).toBeNull();
    expect(sinGuardar()).toBe(false);
  });

  it("abierto, la nota sale solo en el campo; al cerrar vuelve a la tarjeta", async () => {
    await pintar(manual);
    const alternar = (abierto: boolean) => act(async () => {
      const formulario = contenedor.querySelector("details")!;
      formulario.open = abierto;
      formulario.dispatchEvent(new Event("toggle"));
    });
    await alternar(true);
    expect([contenedor.querySelector("p"), nota()]).toEqual([null, "La primera"]);
    await alternar(false);
    expect(contenedor.querySelector("p")?.textContent).toBe("Nota: La primera");
  });

  it("si otra persona cambia la marca y no toqué el formulario, se pone al día", async () => {
    await pintar(manual);
    await pintar(ajena);
    expect([nota(), contenedor.querySelector("select")?.value, titulo(), sinGuardar()]).toEqual(["La de otra persona", "banco", "Resuelto: Banco de ejercicios", false]);
    await pintar(null);
    expect([nota(), titulo(), sinGuardar()]).toEqual(["", "Marcar por corregir", false]);
  });

  it("si lo toqué, no se pierde lo mío, me avisa y puedo quedarme con la suya", async () => {
    await pintar(manual);
    await escribir("La mía");
    await pintar(ajena);
    expect(nota()).toBe("La mía");
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Nota: La de otra persona");
    await act(async () => { boton("Descartar la mía").click(); });
    expect([nota(), contenedor.querySelector("[role=alert]"), sinGuardar()]).toEqual(["La de otra persona", null, false]);
    expect(marcarMock).not.toHaveBeenCalled();
  });

  it("si la cambió y yo no me había enterado, guardar avisa primero; guardar otra vez ya es a sabiendas", async () => {
    marcarMock.mockResolvedValueOnce({ ok: false, actual: ajena }).mockResolvedValueOnce({ ok: true });
    await pintar(manual);
    await escribir("La mía");
    await act(async () => { boton("Guardar").click(); });
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Otra persona cambió esta marca");
    expect([nota(), aviso(), sinGuardar()]).toEqual(["La mía", "", true]);
    await act(async () => { boton("Guardar la mía").click(); });
    expect(marcarMock.mock.calls.map(([datos]) => JSON.parse(String(datos.get("antes"))))).toEqual([manual, ajena]);
    expect([aviso(), contenedor.querySelector("[role=alert]"), sinGuardar()]).toEqual(["Guardado.", null, false]);
  });

  it("al guardar vuelve a pintar la página, salvo que haya algo sin guardar en otro formulario", async () => {
    marcarMock.mockResolvedValue({ ok: true });
    const B = "00000000-0000-4000-8000-000000000004";
    await act(async () => raiz.render(h("div", null, h(Marcar, { turnoId: TURNO, marca: manual }), h(Marcar, { turnoId: B, marca: manual }))));
    const guardarB = () => act(async () => { [...contenedor.querySelectorAll<HTMLButtonElement>("button[type=submit]")][1].click(); });
    await escribir("La de A, a medias");
    await guardarB();
    expect(marcarMock.mock.calls[0][0].get("turno")).toBe(B);
    expect([refresh.mock.calls.length, nota()]).toEqual([0, "La de A, a medias"]);
    await act(async () => { boton("Descartar cambios").click(); });
    await guardarB();
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("si la quitó, también avisa", async () => {
    marcarMock.mockResolvedValueOnce({ ok: false, actual: null });
    await pintar(manual);
    await escribir("La mía");
    await act(async () => { boton("Guardar").click(); });
    expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Otra persona quitó esta marca");
    expect(nota()).toBe("La mía");
  });
});

describe("Actualizar", () => {
  const pedir = vi.fn<() => Promise<unknown>>();
  const responde = (pulso: string) => pedir.mockImplementation(async () => ({ ok: true, redirected: false, json: async () => ({ pulso }) }));
  const pasan = (segundos: number) => act(async () => { await vi.advanceTimersByTimeAsync(segundos * 1000); });
  let oculta = false;

  beforeEach(async () => {
    vi.useFakeTimers();
    oculta = false;
    vi.spyOn(document, "hidden", "get").mockImplementation(() => oculta);
    vi.stubGlobal("fetch", pedir);
    pedir.mockReset();
    responde("uno");
    await act(async () => raiz.render(h(Actualizar)));
  });
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

  it("pregunta cada 15 s y solo vuelve a pintar si hay algo nuevo", async () => {
    await pasan(10);
    expect(contenedor.textContent).toBe("Actualizado hace 10 s");
    expect(pedir).not.toHaveBeenCalled();
    await pasan(50);
    expect(pedir).toHaveBeenCalledTimes(4);
    expect(refresh).toHaveBeenCalledTimes(1);
    responde("dos");
    await pasan(16);
    expect(refresh).toHaveBeenCalledTimes(2);
  });

  it("con la pestaña oculta no pregunta, y al volver lo hace enseguida", async () => {
    oculta = true;
    await pasan(120);
    expect(pedir).not.toHaveBeenCalled();
    oculta = false;
    await pasan(1);
    expect(pedir).toHaveBeenCalledTimes(1);
  });

  it("no actualiza con un formulario a medias y se pone al día al terminar", async () => {
    contenedor.setAttribute("data-sin-guardar", "");
    await pasan(60);
    expect(pedir).not.toHaveBeenCalled();
    expect(contenedor.textContent).toContain("En pausa");
    contenedor.removeAttribute("data-sin-guardar");
    await pasan(1);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("la lista de conversaciones no se vuelve a pintar sola: avisa si hay otros mensajes y la persona pulsa", async () => {
    const lista = document.createElement("div");
    lista.dataset.mensajes = "r1 s1";
    lista.scrollIntoView = vi.fn();
    document.body.append(lista);
    responde("r1 e1 s1 x");
    await pasan(16);
    // Un mensaje de ensayo, una práctica o un quiz no son de esta lista.
    responde("r1 e2 s1 y");
    await pasan(16);
    expect([contenedor.textContent, refresh.mock.calls.length]).toEqual(["Actualizado hace 2 s", 0]);
    // Un pulgar, un error o una marca: no avisa ni dice que está al día.
    responde("r1 e2 s2 y");
    await pasan(16);
    expect(contenedor.textContent).toBe("Actualizado hace 18 s");
    responde("r2 e2 s2 y");
    await pasan(16);
    expect(contenedor.textContent).toBe("Actualizado hace 34 sHay mensajes nuevos ·Actualizar");
    expect(refresh).not.toHaveBeenCalled();
    refresh.mockImplementation(() => { lista.dataset.mensajes = "r2 s2"; });
    await act(async () => boton("Actualizar").click());
    await pasan(1);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(lista.scrollIntoView).toHaveBeenCalledTimes(1);
    expect(contenedor.textContent).toBe("Actualizado hace 1 s");
    lista.remove();
  });

  it.each([
    ["en la página 2 lleva a la 1 con los mismos filtros", "/desarrollador?pestana=conversaciones&senal=pulgar&pagina=2", ["/desarrollador?pestana=conversaciones&senal=pulgar", { scroll: false }]],
    ["en la página 1 la vuelve a pintar", "/desarrollador?pestana=conversaciones&senal=pulgar", null],
  ])("«Actualizar» %s, y no guarda el sitio de lo que se leía", async (_, direccion, destino) => {
    window.history.replaceState(null, "", direccion);
    const lista = document.createElement("main");
    lista.innerHTML = "<div data-mensajes='r1 s1'><ul><li>Uno</li></ul></div>";
    document.body.append(lista);
    const mensajes = lista.querySelector<HTMLElement>("[data-mensajes]")!;
    mensajes.scrollIntoView = vi.fn();
    const mover = vi.fn();
    let arriba = 100;
    vi.stubGlobal("scrollBy", mover);
    vi.spyOn(window, "scrollY", "get").mockReturnValue(500);
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({ top: arriba, height: 80 }) as DOMRect);
    const llega = () => { arriba = 180; mensajes.dataset.mensajes = "r2 s1"; };
    refresh.mockImplementation(llega);
    push.mockImplementation(llega);
    try {
      responde("r2 e1 s1 x");
      await pasan(16);
      await act(async () => boton("Actualizar").click());
      await pasan(1);
      expect(push.mock.calls).toEqual(destino ? [destino] : []);
      expect(refresh).toHaveBeenCalledTimes(destino ? 0 : 1);
      expect(mensajes.scrollIntoView).toHaveBeenCalledTimes(1);
      expect(mover).not.toHaveBeenCalled();
      expect(contenedor.textContent).toBe("Actualizado hace 1 s");
    } finally {
      lista.remove();
      window.history.replaceState(null, "", "/");
    }
  });

  it("si empiezo a escribir mientras llega la respuesta, espera", async () => {
    pedir.mockImplementation(async () => { contenedor.setAttribute("data-sin-guardar", ""); return { ok: true, redirected: false, json: async () => ({ pulso: "x" }) }; });
    await pasan(15);
    expect(pedir).toHaveBeenCalledTimes(1);
    expect(refresh).not.toHaveBeenCalled();
    contenedor.removeAttribute("data-sin-guardar");
    responde("x");
    await pasan(15);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["sin red", () => Promise.reject(new Error("sin red"))],
    ["sin permiso", () => Promise.resolve({ ok: false, redirected: false })],
    ["la sesión terminó y responde el ingreso", () => Promise.resolve({ ok: true, redirected: true })],
  ])("%s: lo dice, no reinicia el tiempo y lo vuelve a intentar", async (_, fallo) => {
    pedir.mockImplementation(fallo);
    await pasan(17);
    expect(contenedor.textContent).toBe("Actualizado hace 17 sNo se pudo actualizar. Se intenta de nuevo.");
    responde("uno");
    await pasan(15);
    expect(contenedor.textContent).not.toContain("No se pudo");
    expect(refresh).toHaveBeenCalledTimes(1);
  });
});

// La lista empieza en 300 px y cada fila mide 80. Se lee con el alumno 12 cortado arriba.
describe("la lectura no salta", () => {
  const fila = (n: number) => ({ clave: String(n), nombre: `Alumno ${n}`, correo: null, href: "/x", actividad: "", conteos: null });
  const TODOS = Array.from({ length: 30 }, (_, i) => i + 1);
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

  it.each([
    ["escribe quien está cortado arriba", 1200, [12], 1200],
    ["escribe otro de los que se ven", 1200, [14], 1280],
    ["escribe uno de más abajo", 1200, [28], 1280],
    ["escribe uno de más arriba", 1200, [3], 1200],
    ["escriben a la vez 4 de los 6 que se ven", 1200, [13, 14, 15, 17], 1520, 460],
    ["al principio de la página se ve llegar", 0, [28], 0],
  ])("%s", async (_, desde, escriben, esperado, ventana = 768) => {
    vi.useFakeTimers();
    let alto = desde;
    let filas = TODOS;
    vi.stubGlobal("innerHeight", ventana);
    vi.spyOn(window, "scrollY", "get").mockImplementation(() => alto);
    vi.stubGlobal("scrollBy", (_x: number, y: number) => { alto += y; });
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      const i = this.tagName === "LI" ? [...this.parentElement!.children].indexOf(this) : -1;
      return { top: (i < 0 ? 0 : 300 + i * 80) - alto, height: i < 0 ? 2700 : 80 } as DOMRect;
    });
    vi.stubGlobal("fetch", async () => ({ ok: true, redirected: false, json: async () => ({ pulso: "m x" }) }));
    const pintar = () => raiz.render(h("div", null, h(Actualizar), h("main", null, h(Alumnos, { filas: filas.map(fila), ensayos: false, ocultos: false }))));
    refresh.mockImplementation(pintar);
    await act(async () => pintar());
    filas = [...escriben, ...TODOS.filter((n) => !escriben.includes(n))];
    await act(async () => { await vi.advanceTimersByTimeAsync(16_000); });
    expect(contenedor.querySelector("li")?.textContent).toBe(`Alumno ${escriben[0]}`);
    expect(alto).toBe(esperado);
  });
});

describe("Alumnos", () => {
  it("busca sin tildes ni mayúsculas, y lo escrito sigue al llegar filas nuevas", async () => {
    const fila = (nombre: string) => ({ clave: nombre, nombre, correo: null, href: "/x", actividad: "", conteos: null });
    const pintar = (...nombres: string[]) => act(async () => raiz.render(h(Alumnos, { filas: nombres.map(fila), ensayos: false, ocultos: false })));
    const cuenta = () => contenedor.querySelector("[role=status]")?.textContent;
    await pintar("Ána Inventada", "Beto Ficticio");
    expect(cuenta()).toBe("2 con cuenta");
    await escribir("ANA", "input");
    expect(contenedor.querySelectorAll("li")).toHaveLength(1);
    expect(cuenta()).toBe("1 de 2 con cuenta");
    await pintar("Ana Dos", "Ána Inventada", "Beto Ficticio");
    expect(contenedor.querySelector("input")?.value).toBe("ANA");
    expect(contenedor.querySelectorAll("li")).toHaveLength(2);
  });

  it("busca también por código y por correo", async () => {
    const fila = (nombre: string, correo: string) => ({ clave: correo, nombre, correo, href: "/x", actividad: "", conteos: null });
    await act(async () => raiz.render(h(Alumnos, { filas: [fila("Ana\u00a0· 20270001", "a@x.example"), fila("Beto\u00a0· 202700-0B", "b@x.example")], ensayos: false, ocultos: false })));
    for (const [buscado, sale] of [["70001", "Ana"], ["202700-0b", "Beto"], ["B@X", "Beto"]]) {
      await escribir(buscado, "input");
      expect([...contenedor.querySelectorAll("li")].map((li) => li.textContent?.split("\u00a0")[0])).toEqual([sale]);
    }
  });

  it("cuenta aparte a quien todavía no entra, y dice «cuentas» en los ensayos", async () => {
    const filas = (cuentas: number, faltan: number) => Array.from({ length: cuentas + faltan }, (_, i) =>
      ({ clave: String(i), nombre: `Alumno ${i}`, correo: null, href: i < cuentas ? "/x" : null, actividad: "", conteos: null }));
    const cuenta = async (cuentas: number, faltan: number, ensayos = false) => {
      await act(async () => raiz.render(h(Alumnos, { filas: filas(cuentas, faltan), ensayos, ocultos: false })));
      return contenedor.querySelector("[role=status]")?.textContent;
    };
    expect([await cuenta(3, 2), await cuenta(1, 0), await cuenta(1, 0, true), await cuenta(2, 1, true)])
      .toEqual(["3 con cuenta · 2 por entrar", "1 con cuenta", "1 cuenta", "2 cuentas · 1 por entrar"]);
    await cuenta(3, 2);
    await escribir("4", "input");
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe("0 de 3 con cuenta · 1 de 2 por entrar");
  });
});

describe("Revisar", () => {
  it("cambia de «Guardando…» a «Guardado.» sin otra interacción y refresca", async () => {
    let resolver!: (valor: { ok: boolean }) => void;
    validarMock.mockReturnValueOnce(new Promise((r) => { resolver = r; }));

    await act(async () => raiz.render(h(Revisar, { turnoId: TURNO, validado: null })));
    await act(async () => { boton("Es un error").click(); });

    expect(contenedor.textContent).toContain("✓ Error confirmado");
    expect(aviso()).toBe("Guardando…");
    expect(boton("Deshacer").disabled).toBe(true);
    expect(refresh).not.toHaveBeenCalled();

    await act(async () => resolver({ ok: true }));

    expect(aviso()).toBe("Guardado.");
    expect(boton("Deshacer").disabled).toBe(false);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it.each([
    ["devuelve ok: false", () => Promise.resolve({ ok: false })],
    ["falla la red", () => Promise.reject(new Error("sin red"))],
  ])("si %s, revierte el estado y muestra error sin quedarse en «Guardando…»", async (_, fallo) => {
    validarMock.mockImplementationOnce(fallo);

    await act(async () => raiz.render(h(Revisar, { turnoId: TURNO, validado: null })));
    await act(async () => { boton("No lo es").click(); });

    expect(aviso()).toBe("No se pudo guardar. Intenta de nuevo.");
    expect(boton("Es un error").disabled).toBe(false);
    expect(boton("No lo es").disabled).toBe(false);
    expect(refresh).not.toHaveBeenCalled();
  });
});
