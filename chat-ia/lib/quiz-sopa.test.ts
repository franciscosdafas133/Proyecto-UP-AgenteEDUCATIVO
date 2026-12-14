import { describe, expect, it } from "vitest";
import { buscarEnSopa, filasSopa, palabraEnTramo, palabrasDeValor, tramoSopa } from "./quiz-sopa";

const filas = filasSopa("YAXCERCA\nSXXXXXXX\nIXISAXXX");

describe("sopa de letras", () => {
  it("arma la palabra entre la primera y la última letra en línea recta", () => {
    expect(palabraEnTramo(filas, tramoSopa([0, 3], [0, 7])!)).toBe("CERCA");
    expect(palabraEnTramo(filas, tramoSopa([2, 4], [2, 2])!)).toBe("ASI");
    expect(palabraEnTramo(filas, tramoSopa([1, 0], [2, 0])!)).toBe("SI");
  });

  it("no acepta un tramo torcido ni una sola letra", () => {
    expect(tramoSopa([0, 0], [1, 2])).toBeNull();
    expect(tramoSopa([1, 1], [1, 1])).toBeNull();
  });

  it("ubica una palabra con tilde en cualquier dirección para resaltarla", () => {
    expect(buscarEnSopa(filas, "así")).toEqual([[2, 4], [2, 3], [2, 2]]);
    expect(buscarEnSopa(filas, "lejos")).toBeNull();
  });

  it("lee la lista guardada", () => {
    expect(palabrasDeValor(" ya, cerca ,, ")).toEqual(["ya", "cerca"]);
    expect(palabrasDeValor(undefined)).toEqual([]);
  });
});
