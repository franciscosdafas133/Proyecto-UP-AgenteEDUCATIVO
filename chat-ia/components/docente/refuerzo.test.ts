// @vitest-environment jsdom

import { act, createElement as h, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { Refuerzo } from "./Refuerzo";

const acciones = vi.hoisted(() => ({ marcarTrabajado: vi.fn(), deshacerTrabajado: vi.fn() }));
vi.mock("@/app/docente/refuerzos", () => acciones);

let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  acciones.marcarTrabajado.mockReset().mockResolvedValue({ ok: true });
  acciones.deshacerTrabajado.mockReset().mockResolvedValue({ ok: true });
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

const pintar = (props: Partial<ComponentProps<typeof Refuerzo>> = {}) =>
  act(async () => raiz.render(h(Refuerzo, { seccion: "s1", tema: "coma", marca: null, ...props })));
const boton = (nombre: string) => [...contenedor.querySelectorAll("button")].find((b) => b.textContent === nombre);
const pulsar = (nombre: string) => act(async () => boton(nombre)!.click());
const elegir = (nombre: string) => act(async () => [...contenedor.querySelectorAll("label")].find((l) => l.textContent === nombre)!.click());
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
});

it("marcado hoy, se ve el día y solo se puede deshacer", async () => {
  await pintar({ marca: { id: "r1", dia: "6 de enero", deHoy: true } });
  expect(contenedor.querySelector('[role="status"]')!.textContent).toBe("Trabajado el 6 de enero");
  expect(boton("Marcar como trabajado")).toBeUndefined();
  await pulsar("Deshacer");
  expect(acciones.deshacerTrabajado).toHaveBeenCalledWith("r1");
});

it("marcado otro día, se puede marcar de nuevo", async () => {
  await pintar({ marca: { id: "r1", dia: "6 de enero", deHoy: false } });
  expect(contenedor.textContent).toContain("Trabajado el 6 de enero");
  expect(boton("Marcar como trabajado")).toBeDefined();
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

it("mientras guarda no se puede tocar otra vez", async () => {
  let terminar!: (valor: { ok: boolean }) => void;
  acciones.marcarTrabajado.mockReturnValue(new Promise((listo) => { terminar = listo; }));
  await pintar();
  await pulsar("Marcar como trabajado");
  await elegir("Tarea");
  await pulsar("Guardar");
  expect(contenedor.querySelector("fieldset")!.disabled).toBe(true);
  await act(async () => terminar({ ok: true }));
  expect(acciones.marcarTrabajado).toHaveBeenCalledTimes(1);
});
