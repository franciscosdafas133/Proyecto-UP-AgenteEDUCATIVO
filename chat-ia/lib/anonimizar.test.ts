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
  ["tarea_000123456.pdf", "tarea_[codigo].pdf"],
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
  // El nombre del tutor no es un dato personal.
  ["¡Hola! Soy EDÜKA, tu tutor de lenguaje.", "¡Hola! Soy EDÜKA, tu tutor de lenguaje."],
  ["Soy Pluma Académica, tu tutor.", "Soy Pluma Académica, tu tutor."],
  ["Hola, soy Ana. ¿Eres EDÜKA?", "Hola, soy [nombre]. ¿Eres EDÜKA?"],
];

describe("anonimizar", () => {
  it.each(casos)("%s", (entrada, esperado) => {
    expect(anonimizar(entrada)).toBe(esperado);
  });
});

describe("anonimizarEstado", () => {
  it("conserva el UUID y la pista del banco, y anonimiza lo que escribió el alumno", () => {
    const operacion = "aaaaaaaa-aaaa-4aaa-9123-45678abcde";
    const pista = 'Ayuda 1 de 4 · Dónde mirar: Fíjate en "a María".';
    const guardado = anonimizarEstado({
      operaciones: [operacion],
      mensajes_ultimo: [{ tipo: "ayuda", texto: pista }],
      respuestas: ["987654321"],
      cita_ultima: { texto: "Sergio le compró flores para María.", pagina: 101 },
      ideas: [{ texto: "soy María", estado: "construida", idea: 'El objeto indirecto es "a María".' }],
    }) as {
      operaciones: string[];
      mensajes_ultimo: { texto: string }[];
      respuestas: string[];
      cita_ultima: { texto: string };
      ideas: { texto: string; idea: string }[];
    };

    expect(guardado.operaciones).toEqual([operacion]);
    expect(guardado.mensajes_ultimo[0].texto).toBe(pista);
    expect(guardado.cita_ultima.texto).toBe("Sergio le compró flores para María.");
    expect(guardado.respuestas[0]).toBe("[telefono]");
    expect(guardado.ideas[0].texto).toBe("soy [nombre]");
    expect(guardado.ideas[0].idea).toBe('El objeto indirecto es "a María".');
  });
});

describe("anonimizar con textos raros (T56)", () => {
  it("no tarda más de lo normal y sigue tapando correos", () => {
    for (const c of [".", "-", "a.", "0", "_", "+", "%", "a-"]) {
      const texto = c.repeat(Math.floor(12_000 / c.length)) + " escríbeme a ana.perez@up.edu.pe";
      const inicio = performance.now();
      const salida = anonimizar(texto);
      expect(performance.now() - inicio).toBeLessThan(150);
      expect(salida).not.toContain("ana.perez@up.edu.pe");
    }
  });
});

