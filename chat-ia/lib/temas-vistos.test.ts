import { expect, it } from "vitest";
import { TEMAS } from "./temas";
import { gruposDeTemas } from "./temas-vistos";

const ids = (fecha?: string) => gruposDeTemas(fecha).map(({ temas }) => temas.map((t) => t.id));
const TODOS = TEMAS.map((t) => t.id);

it.each([undefined, "2026-12-27", "2027-01-04"])("sin nada visto (%s) sale la lista de siempre, sin títulos", (fecha) => {
  expect(gruposDeTemas(fecha)).toEqual([{ temas: TEMAS }]);
});

it.each([
  ["2027-01-12",
    ["estructura", "acentuacion", "sustantivo", "adjetivo", "articulo", "letras", "lecturas"],
    ["adverbio", "pronombres", "verbo", "verboides", "nexos", "coma", "punto-y-coma", "oracion", "sujeto", "objetos",
      "circunstancial", "predicativos", "voz-pasiva", "correo", "repaso"]],
  // La coma tiene clase ese mismo día: todavía no cuenta.
  ["2027-01-29",
    ["estructura", "acentuacion", "sustantivo", "adjetivo", "articulo", "adverbio", "pronombres", "verbo", "verboides",
      "nexos", "letras", "lecturas"],
    ["coma", "punto-y-coma", "oracion", "sujeto", "objetos", "circunstancial", "predicativos", "voz-pasiva", "correo", "repaso"]],
  ["2027-02-17", TODOS.filter((id) => id !== "correo"), ["correo"]],
])("el %s cada tema cae donde dice el calendario", (fecha, vistos, despues) => {
  expect(ids(fecha)).toEqual([vistos, despues]);
});

it.each([
  ["lecturas", "2027-01-06", "2027-01-07"],
  ["repaso", "2027-02-15", "2027-02-16"],
  // Con varias clases, basta la primera parte ya dada por completo.
  ["acentuacion", "2027-01-05", "2027-01-06"],
  ["verbo", "2027-01-20", "2027-01-21"],
])("%s se ve desde el día siguiente a su clase", (id, clase, siguiente) => {
  expect(ids(clase)[0]).not.toContain(id);
  expect(ids(siguiente)[0]).toContain(id);
});

it("ningún día falta ni se repite un tema", () => {
  for (let dia = Date.parse("2027-01-01"); dia < Date.parse("2027-02-28"); dia += 86_400_000) {
    const fecha = new Date(dia).toISOString().slice(0, 10);
    expect(ids(fecha).flat().sort(), fecha).toEqual([...TODOS].sort());
  }
});
