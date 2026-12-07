import { describe, expect, it } from "vitest";
import { anonimizar, anonimizarEstado } from "./anonimizar";

const casos: Array<[string, string]> = [
  ["soy Ana Torres", "soy [nombre]"],
  ["Me llamo Luis Pérez", "Me llamo [nombre]"],
  ["Mi nombre es Carla Díaz", "Mi nombre es [nombre]"],
  ["hola, soy María", "hola, soy [nombre]"],
  ["DNI 12345678", "[dni]"],
  ["dni: 12.345.678", "[dni]"],
  ["documento 12 345 678", "[dni]"],
  ["mi código es 000123456", "mi código es [codigo]"],
  ["alumno 000654321", "alumno [codigo]"],
  ["correo ana@up.edu.pe", "correo [correo]"],
  ["escribe a a.b+c@alum.up.edu.pe", "escribe a [correo]"],
  ["celular 987654321", "[telefono]"],
  ["llámame al 987 654 321", "[telefono]"],
  ["+51 987654321", "[telefono]"],
  ["teléfono 014445566", "[telefono]"],
  ["el año 2026", "el año 2026"],
  ["hay 2024 palabras", "hay 2024 palabras"],
  ["página 12", "página 12"],
  ["son 150 alumnos", "son 150 alumnos"],
  ["el verbo ser", "el verbo ser"],
  ["hiato y diptongo", "hiato y diptongo"],
  ["soy el verbo", "soy el verbo"],
  ["Pedro llegó tarde", "[nombre] llegó tarde"],
  ["Lucía estudia", "[nombre] estudia"],
  ["Diego y Sofía", "[nombre] y [nombre]"],
  ["un número de página 8", "un número de página 8"],
  ["código de aula 12", "código de aula 12"],
  ["fijo: 014447788", "[telefono]"],
  ["Ana escribió el ensayo", "[nombre] escribió el ensayo"],
  ["mi DNI es 12345678", "mi [dni]"],
  ["mi DNI es 12.345.678", "mi [dni]"],
  ["José llegó", "[nombre] llegó"],
  ["nos vemos mañana", "nos vemos mañana"],
  ["Mañana estudio", "Mañana estudio"],
  ["la rosa es roja", "la rosa es roja"],
  ["soy Ana María Torres", "soy [nombre]"],
  ["DNI 12-345-678", "[dni]"],
  ["código 12345678", "código [codigo]"],
  ["Mi número fijo es (01) 234-5678", "Mi número [telefono]"],
  ["1941234567", "1941234567"],
  ["Soy María del Pilar Rojas", "Soy [nombre]"],
  ["SOY ELENA RÍOS", "SOY [nombre]"],
  ["documento N.º 12.345.678", "[dni]"],
  ["código: 12345678", "código: [codigo]"],
];

describe("anonimizar", () => {
  it.each(casos)("%s", (entrada, esperado) => {
    expect(anonimizar(entrada)).toBe(esperado);
  });
});

describe("anonimizarEstado", () => {
  it("conserva el UUID de la operación y anonimiza el teléfono del mensaje", () => {
    const operacion = "aaaaaaaa-aaaa-4aaa-9123-45678abcde";
    const guardado = anonimizarEstado({
      operaciones: [operacion],
      mensajes_ultimo: [{ tipo: "sigue", texto: "987654321" }],
    }) as { operaciones: string[]; mensajes_ultimo: { texto: string }[] };

    expect(guardado.operaciones).toEqual([operacion]);
    expect(guardado.mensajes_ultimo[0].texto).toBe("[telefono]");
  });
});
