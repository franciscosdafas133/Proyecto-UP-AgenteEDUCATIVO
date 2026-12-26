// @vitest-environment jsdom

import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import calendario from "@/lib/calendario-2027-0.json";
import Ciclo from "./Ciclo";

let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // El reloj del teléfono no cuenta.
  vi.useFakeTimers({ now: new Date("2030-06-15T12:00:00Z"), toFake: ["Date"] });
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const montar = (fecha: string) => act(async () => raiz.render(h(Ciclo, { fecha })));
const textos = (selector: string) => [...contenedor.querySelectorAll(selector)].map((el) => el.textContent?.trim());
const semanas = () => textos(".ciclo-ruta .sr-only");
const abrir = () => act(async () => contenedor.querySelector<HTMLButtonElement>(".ciclo-abrir")!.click());
const dia = (nombre: string) => contenedor.querySelector<HTMLButtonElement>(`.ciclo-dias button[aria-label^="${nombre}"]`);
const detalle = () => textos(".ciclo-detalle > *");
const elegidos = () => [...contenedor.querySelectorAll('.ciclo-dias [aria-pressed="true"]')].map((el) => el.getAttribute("aria-label"));

const PC1 = "Próxima evaluación: Práctica calificada 1 · miércoles 13 de enero";
const EMPIEZA = ["lunes 4 de enero", "Estructura del texto"];

describe("cada fecha", () => {
  it.each([
    // fecha, título y rango, semana actual, líneas, detalle al abrir
    ["2027-01-03", ["Las clases empiezan el lunes 4 de enero"], 0, [PC1], EMPIEZA],
    ["2027-01-04", ["Semana 1 de 7", "del 4 al 10 de enero"], 1, ["Hoy: Estructura del texto", PC1], ["Hoy, lunes 4 de enero", "Estructura del texto"]],
    ["2027-01-08", ["Semana 1 de 7", "del 4 al 10 de enero"], 1, ["Hoy: No hay clase", PC1], ["Hoy, viernes 8 de enero", "No hay clase"]],
    ["2027-01-10", ["Semana 1 de 7", "del 4 al 10 de enero"], 1, ["Hoy: No hay clase", PC1], ["lunes 11 de enero", "Grados del adjetivo · Artículo"]],
    ["2027-01-13", ["Semana 2 de 7", "del 11 al 17 de enero"], 2, ["Hoy: Práctica calificada 1"], ["Hoy, miércoles 13 de enero", "Práctica calificada 1"]],
    ["2027-01-21", ["Semana 3 de 7", "del 18 al 24 de enero"], 3, ["Hoy: Verbos irregulares · Análisis de texto", "Mañana: Examen parcial"],
      ["Hoy, jueves 21 de enero", "Verbos irregulares · Análisis de texto"]],
    ["2027-01-22", ["Semana 3 de 7", "del 18 al 24 de enero"], 3, ["Hoy: Examen parcial"], ["Hoy, viernes 22 de enero", "Examen parcial"]],
    ["2027-01-23", ["Semana 3 de 7", "del 18 al 24 de enero"], 3,
      ["Hoy: No hay clase", "Próxima evaluación: Práctica calificada 2 · martes 2 de febrero"], ["lunes 25 de enero", "Verboides"]],
    ["2027-02-16", ["Semana 7 de 7", "del 15 al 17 de febrero"], 7, ["Hoy: Sin tema nuevo", "Mañana: Examen final"], ["Hoy, martes 16 de febrero", "Sin tema nuevo"]],
    ["2027-02-17", ["Semana 7 de 7", "del 15 al 17 de febrero"], 7, ["Hoy: Examen final"], ["Hoy, miércoles 17 de febrero", "Examen final"]],
    ["2027-02-18", ["El curso terminó. Puedes seguir repasando."], 8, [], ["miércoles 17 de febrero", "Examen final"]],
  ])("%s", async (fecha, cabecera, actual, lineas, alAbrir) => {
    await montar(fecha);
    expect(textos(".ciclo-titulo, .ciclo-rango")).toEqual(cabecera);
    expect(textos(".ciclo > p:not(.ciclo-rango)")).toEqual(lineas);
    expect(semanas().map((s) => s!.split(", ")[1])).toEqual(calendario.semanas.map(({ semana }) =>
      semana < actual ? "terminada" : semana === actual ? "actual" : "por empezar"));
    expect(contenedor.querySelectorAll(".ciclo-punto svg")).toHaveLength(Math.max(actual - 1, 0));
    await abrir();
    expect(detalle()).toEqual(alAbrir);
    expect(elegidos()).toHaveLength(1);
  });
});

it("la línea es una lista que dice la semana, su estado y su evaluación", async () => {
  await montar("2027-01-21");
  expect(contenedor.querySelector("ol")!.getAttribute("role")).toBe("list");
  expect(semanas()).toEqual([
    "Semana 1, terminada", "Semana 2, terminada, Práctica calificada 1", "Semana 3, actual, Examen parcial", "Semana 4, por empezar",
    "Semana 5, por empezar, Práctica calificada 2", "Semana 6, por empezar, Práctica calificada 3", "Semana 7, por empezar, Examen final",
  ]);
  expect(textos(".ciclo-prueba")).toEqual(["PC1", "Parcial", "PC2", "PC3", "Final"]);
});

it("el calendario empieza cerrado, abre con los días del curso y se cierra", async () => {
  await montar("2027-01-21");
  const boton = contenedor.querySelector(".ciclo-abrir")!;
  expect([boton.textContent, boton.getAttribute("aria-expanded")]).toEqual(["Ver calendario ▾", "false"]);
  expect(contenedor.querySelector(".ciclo-dias")).toBeNull();

  await abrir();
  expect([boton.textContent, boton.getAttribute("aria-expanded")]).toEqual(["Ocultar calendario ▴", "true"]);
  expect(contenedor.querySelectorAll(".ciclo-dias button")).toHaveLength(33);
  expect(dia("jueves 18 de febrero")).toBeNull();
  expect(dia("viernes 19 de febrero")).toBeNull();
  expect(dia("sábado")).toBeNull();
  expect(dia("viernes 8")!.getAttribute("aria-label")).toBe("viernes 8 de enero, pasado, sin clase");
  expect(dia("viernes 8")!.hasAttribute("data-sin-clase")).toBe(true);
  expect(dia("viernes 22")!.getAttribute("aria-label")).toBe("viernes 22 de enero, Examen parcial");
  expect(dia("viernes 22")!.textContent).toBe("22Parcial");
  expect([...contenedor.querySelectorAll(".ciclo-dias [data-evaluacion]")].map((el) => el.textContent))
    .toEqual(["13PC1", "22Parcial", "2PC2", "9PC3", "17Final"]);
  expect(dia("miércoles 17")!.style.gridColumn).toMatch(/^4/);
  expect(elegidos()).toEqual(["jueves 21 de enero, hoy"]);

  await abrir();
  expect(contenedor.querySelector(".ciclo-dias")).toBeNull();
});

it("al tocar un día se lee qué toca, y vuelve a hoy al reabrir o al cambiar la fecha", async () => {
  await montar("2027-01-21");
  await abrir();
  await act(async () => dia("martes 2 de febrero")!.click());
  expect(detalle()).toEqual(["martes 2 de febrero", "Práctica calificada 2"]);
  expect(elegidos()).toEqual(["martes 2 de febrero, Práctica calificada 2"]);

  await montar("2027-01-22");
  expect(detalle()).toEqual(["Hoy, viernes 22 de enero", "Examen parcial"]);

  await act(async () => dia("viernes 8")!.click());
  expect(detalle()).toEqual(["viernes 8 de enero", "No hay clase"]);
  await abrir();
  await abrir();
  expect(detalle()).toEqual(["Hoy, viernes 22 de enero", "Examen parcial"]);
});

it("si el calendario cambia, la pieza cambia con él", async () => {
  const { semanas: originales, evaluaciones } = structuredClone(calendario);
  try {
    calendario.semanas.push({ semana: 8, desde: "2027-02-22", hasta: "2027-03-02" });
    calendario.evaluaciones.push({ id: "practica-4", fecha: "2027-02-08" });
    await montar("2027-02-22");
    expect(textos(".ciclo-titulo, .ciclo-rango")).toEqual(["Semana 8 de 8", "del 22 de febrero al 2 de marzo"]);
    expect(semanas()[5]).toBe("Semana 6, terminada, practica-4, Práctica calificada 3");
    expect(textos(".ciclo-ruta li:nth-child(6) .ciclo-prueba")).toEqual(["practica-4", "PC3"]);
  } finally {
    calendario.semanas = originales;
    calendario.evaluaciones = evaluaciones;
  }
});

it("si hoy no está en la cuadrícula, al abrir se salta el día sin clase", async () => {
  calendario.sin_clase.push("2027-01-11");
  try {
    await montar("2027-01-10");
    await abrir();
    expect(elegidos()).toEqual(["martes 12 de enero"]);
  } finally {
    calendario.sin_clase.pop();
  }
});
