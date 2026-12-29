// @vitest-environment jsdom

import { act, createElement as h, startTransition, Suspense, use, useState, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { Refuerzo } from "./Refuerzo";

const acciones = vi.hoisted(() => ({ marcarTrabajado: vi.fn(), deshacerTrabajado: vi.fn(), porQueNoMarcar: vi.fn() }));
vi.mock("@/app/docente/refuerzos", () => acciones);

const HOY = { id: "r1", dia: "6 de enero", deHoy: true };
const OTRO_DIA = { id: "r0", dia: "3 de enero", deHoy: false };

let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  acciones.marcarTrabajado.mockReset().mockResolvedValue({ ok: true, marca: HOY });
  acciones.porQueNoMarcar.mockReset().mockResolvedValue(undefined);
  acciones.deshacerTrabajado.mockReset().mockResolvedValue({ ok: true, marca: null });
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

const pintar = (props: Partial<ComponentProps<typeof Refuerzo>> = {}) =>
  act(async () => raiz.render(h(Refuerzo, { seccion: "s1", tema: "coma", marca: null, datosPrueba: false, ...props })));
const boton = (nombre: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === nombre);
const pulsar = (nombre: string) => act(async () => boton(nombre)!.click());
const elegir = (nombre: string) => act(async () => [...contenedor.querySelectorAll("label")].find((l) => l.textContent === nombre)!.click());
const estado = () => contenedor.querySelector('[role="status"]')!.textContent;
const alerta = () => contenedor.querySelector('[role="alert"]')!.textContent;

it("pide al menos una forma, guarda las elegidas y cierra", async () => {
  await pintar();
  await pulsar("Marcar como trabajado");
  expect([...contenedor.querySelectorAll("label")].map((l) => l.textContent)).toEqual(["Explicación", "Ejercicios en clase", "Trabajo en grupo", "Tarea"]);
  expect(boton("Guardar")!.disabled).toBe(true);
  await elegir("Explicación");
  await elegir("Tarea");
  await elegir("Trabajo en grupo");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(acciones.marcarTrabajado.mock.calls).toEqual([["s1", "coma", ["explicacion", "grupo"]]]);
  expect(contenedor.querySelector("fieldset")).toBeNull();
  expect(estado()).toBe("Trabajado el 6 de enero");
  expect(document.activeElement).toBe(contenedor.firstElementChild);
});

it("marcado hoy, se ve el día y solo se puede deshacer", async () => {
  await pintar({ marca: { id: "r1", dia: "6 de enero", deHoy: true } });
  expect(contenedor.querySelector('[role="status"]')!.textContent).toBe("Trabajado el 6 de enero");
  expect(boton("Marcar como trabajado")).toBeUndefined();
  await pulsar("Deshacer");
  expect(acciones.deshacerTrabajado).toHaveBeenCalledWith("s1", "coma", "r1");
  expect(estado()).toBe("");
  expect(boton("Marcar como trabajado")!.disabled).toBe(false);
});

it("marcado otro día, se puede marcar de nuevo y ya no deshacer", async () => {
  await pintar({ marca: { id: "r1", dia: "6 de enero", deHoy: false } });
  expect(contenedor.textContent).toContain("Trabajado el 6 de enero");
  expect(boton("Marcar como trabajado")).toBeDefined();
  expect(boton("Deshacer")).toBeUndefined();
});

it("en una pestaña abierta desde ayer, deshacer avisa y deja la marca de ayer", async () => {
  acciones.deshacerTrabajado.mockResolvedValue({ ok: false, mensaje: "Solo se puede deshacer el mismo día.", marca: { ...HOY, deHoy: false } });
  await pintar({ marca: HOY });
  await pulsar("Deshacer");
  expect(alerta()).toBe("Solo se puede deshacer el mismo día.");
  expect(estado()).toBe("Trabajado el 6 de enero");
  expect(boton("Deshacer")).toBeUndefined();
  expect(boton("Marcar como trabajado")!.disabled).toBe(false);
});

it("con los datos de prueba encendidos sale la frase y no se abren las opciones", async () => {
  const frase = "Apaga los datos de prueba para marcar.";
  await pintar();
  await pulsar("Marcar como trabajado");
  await pintar({ datosPrueba: true });
  expect(contenedor.querySelector("fieldset")).toBeNull();
  acciones.porQueNoMarcar.mockResolvedValue(frase);
  await pulsar("Marcar como trabajado");
  expect(alerta()).toBe(frase);
  expect(contenedor.querySelector("fieldset")).toBeNull();
  await pintar();
  expect(alerta()).toBe("");
  await pulsar("Marcar como trabajado");
  expect(contenedor.querySelector("fieldset")).not.toBeNull();
  expect(acciones.porQueNoMarcar).toHaveBeenCalledTimes(1);
});

it("si se apagaron los datos y la sala no terminó de repintarse, igual se puede marcar", async () => {
  await pintar({ datosPrueba: true });
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(estado()).toBe("Trabajado el 6 de enero");
});

it("sin sección pide elegir una y no abre las opciones", async () => {
  await pintar({ seccion: undefined });
  await pulsar("Marcar como trabajado");
  expect(alerta()).toBe("Elige una sección primero.");
  expect(contenedor.querySelector("fieldset")).toBeNull();
});

it.each([["la base lo rechaza", async () => ({ ok: false, mensaje: "No se pudo guardar. Inténtalo de nuevo." })],
  ["se cae la red", async () => { throw new Error("sin red"); }]])("si %s, lo dice y se reintenta sin elegir otra vez", async (_, falla) => {
  acciones.marcarTrabajado.mockImplementationOnce(falla);
  await pintar();
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(alerta()).toMatch(/^No se pudo guardar.*Inténtalo de nuevo\.$/);
  await pulsar("Guardar");
  expect(acciones.marcarTrabajado).toHaveBeenCalledTimes(2);
  expect(acciones.marcarTrabajado).toHaveBeenLastCalledWith("s1", "coma", ["tarea"]);
  expect(alerta()).toBe("");
});

// Así refresca Next la página tras una acción: en una transición que espera a la sala nueva, y aquí esa sala nunca llega.
it("si la sala nunca termina de repintarse, guardar y deshacer igual se confirman", async () => {
  let refrescar!: () => void;
  function Pagina() {
    const [sala, setSala] = useState<Promise<null> | null>(null);
    refrescar = () => startTransition(() => setSala(new Promise(() => {})));
    if (sala) use(sala);
    return h(Refuerzo, { seccion: "s1", tema: "coma", marca: null, datosPrueba: false });
  }
  acciones.marcarTrabajado.mockImplementation(async () => { refrescar(); return { ok: true, marca: HOY }; });
  acciones.deshacerTrabajado.mockImplementation(async () => { refrescar(); return { ok: true, marca: OTRO_DIA }; });
  await act(async () => raiz.render(h(Suspense, null, h(Pagina))));
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(estado()).toBe("Trabajado el 6 de enero");
  expect(boton("Marcar como trabajado")).toBeUndefined();
  expect(boton("Deshacer")!.disabled).toBe(false);
  await pulsar("Deshacer");
  expect(estado()).toBe("Trabajado el 3 de enero");
  expect(boton("Marcar como trabajado")!.disabled).toBe(false);
});

it("si la sala trae después otra cosa, manda la sala", async () => {
  await pintar();
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  await pintar({ marca: { ...HOY } });
  expect(estado()).toBe("Trabajado el 6 de enero");
  await pintar({ marca: OTRO_DIA });
  expect(estado()).toBe("Trabajado el 3 de enero");
  await pintar();
  expect(estado()).toBe("");
});

it("si ya estaba marcado hoy, lo dice y muestra esa marca", async () => {
  acciones.marcarTrabajado.mockResolvedValue({ ok: false, mensaje: "Ya estaba marcado hoy.", marca: HOY });
  await pintar();
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(alerta()).toBe("Ya estaba marcado hoy.");
  expect(estado()).toBe("Trabajado el 6 de enero");
  expect(contenedor.querySelector("fieldset")).toBeNull();
});

it("si no se pudo deshacer, la marca sigue y se reintenta", async () => {
  acciones.deshacerTrabajado.mockResolvedValueOnce({ ok: false, mensaje: "No se pudo deshacer. Inténtalo de nuevo." });
  await pintar({ marca: HOY });
  await pulsar("Deshacer");
  expect(alerta()).toBe("No se pudo deshacer. Inténtalo de nuevo.");
  expect(estado()).toBe("Trabajado el 6 de enero");
  await pulsar("Deshacer");
  expect(estado()).toBe("");
});

it("mientras guarda no se puede tocar otra vez", async () => {
  let terminar!: (valor: unknown) => void;
  const espera = () => new Promise((listo) => { terminar = listo; });
  acciones.marcarTrabajado.mockImplementation(espera);
  acciones.deshacerTrabajado.mockImplementation(espera);
  await pintar();
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  await pulsar("Guardando…");
  expect(contenedor.querySelector("fieldset")!.disabled).toBe(true);
  await act(async () => terminar({ ok: true, marca: HOY }));
  expect(acciones.marcarTrabajado).toHaveBeenCalledTimes(1);
  await pulsar("Deshacer");
  expect(boton("Deshacer")!.disabled).toBe(true);
  await act(async () => terminar({ ok: true, marca: null }));
});
