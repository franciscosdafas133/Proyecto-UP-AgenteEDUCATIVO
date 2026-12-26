import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { MAX_PAGINA_PDF, MIN_PAGINA_PDF, paginaImpresa, paginasImpresasEnTexto } from "./pagina-impresa";

const CORPUS_RUTA = path.resolve(__dirname, "../../workflow/arquitectura/material/extraido/corpus-grafo.jsonl");

function verificarLetraPorLetra(texto: string, esperadoFinal: string) {
  const numerosFinales = esperadoFinal.match(/\d+/g) ?? [];
  let vistos = 0;
  for (let i = 1; i <= texto.length; i += 1) {
    const parcial = paginasImpresasEnTexto(texto.slice(0, i), true);
    const numerosParciales = parcial.match(/\d+/g) ?? [];
    expect(numerosParciales.length, `prefijo «${texto.slice(0, i)}» → «${parcial}»`).toBeGreaterThanOrEqual(vistos);
    expect(numerosParciales.length, `prefijo «${texto.slice(0, i)}» → «${parcial}»`).toBeLessThanOrEqual(numerosFinales.length);
    for (let k = 0; k < numerosParciales.length; k += 1) {
      expect(numerosParciales[k], `número #${k} cambió en «${texto.slice(0, i)}» → «${parcial}»`).toBe(numerosFinales[k]);
    }
    vistos = numerosParciales.length;
  }
  expect(paginasImpresasEnTexto(texto, false)).toBe(esperadoFinal);
}

describe("paginaImpresa", () => {
  it("coincide con page_impresa en todas las páginas del corpus 2027-0 y con los testigos", () => {
    const filas = readFileSync(CORPUS_RUTA, "utf8")
      .split("\n")
      .filter((ln) => ln.trim())
      .map((ln) => JSON.parse(ln) as { page: number; page_impresa: number; title: string });

    expect(filas).toHaveLength(152);
    for (const fila of filas) {
      expect(paginaImpresa(fila.page), `p. PDF ${fila.page}`).toBe(fila.page_impresa);
    }

    const porTitulo = (fragmento: string) => filas.find((f) => f.title.includes(fragmento))!;
    expect(paginaImpresa(porTitulo("ESTRUCTURA DE PÁRRAFO ANALIZANTE").page)).toBe(3);
    expect(paginaImpresa(porTitulo("TILDE DIACRÍTICA").page)).toBe(10);
    expect(paginaImpresa(porTitulo("EJERCICIOS DE REPASO").page)).toBe(141);
  });

  it("devuelve null fuera del rango impreso del manual", () => {
    for (const invalida of [-1, 0, 1, 2, 3, 4, 157, 200, 14.5, Number.NaN]) {
      expect(paginaImpresa(invalida)).toBeNull();
    }
    expect(paginaImpresa(MIN_PAGINA_PDF)).toBe(1);
    expect(paginaImpresa(MAX_PAGINA_PDF)).toBe(152);
  });
});

describe("paginasImpresasEnTexto", () => {
  it("convierte todas las formas de cita del manual y la línea Fuente:", () => {
    expect(paginasImpresasEnTexto("El párrafo analizante tiene oración temática (p. 7).")).toBe(
      "El párrafo analizante tiene oración temática (p. 3).",
    );
    expect(paginasImpresasEnTexto("Revísalo en la p. 15 del manual.")).toBe("Revísalo en la p. 11 del manual.");
    expect(paginasImpresasEnTexto("Estudia pp. 15–18 y págs. 12-19.")).toBe("Estudia pp. 11–14 y págs. 8-15.");
    expect(paginasImpresasEnTexto("Consulta (p. 15, 17) y (p. 15 y p. 17).")).toBe(
      "Consulta (p. 11, 13) y (p. 11 y p. 13).",
    );
    expect(paginasImpresasEnTexto("También en (p. 15 y 17) y (p. 12, p. 14).")).toBe(
      "También en (p. 11 y 13) y (p. 8, p. 10).",
    );
    expect(paginasImpresasEnTexto("En la página 15 y las páginas 12 a 19.")).toBe(
      "En la página 11 y las páginas 8 a 15.",
    );
    expect(paginasImpresasEnTexto("Consulta pág 14, página **14** y p. 14 y 15.")).toBe(
      "Consulta pág 10, página **10** y p. 10 y 11.",
    );
    expect(paginasImpresasEnTexto("En (manual, p. 14) y (material del curso, p. 7).")).toBe(
      "En (manual, p. 10) y (material del curso, p. 3).",
    );
    expect(paginasImpresasEnTexto("Ver (manual del curso, p. 14) y (Manual de Nivelación en Lenguaje, p. 14).")).toBe(
      "Ver (manual del curso, p. 10) y (Manual de Nivelación en Lenguaje, p. 10).",
    );
    expect(paginasImpresasEnTexto("Ver (tilde diacrítica, p. 14), (ver Acentuación, p. 14) y (Acentuación, p. 14).")).toBe(
      "Ver (tilde diacrítica, p. 10), (ver Acentuación, p. 10) y (Acentuación, p. 10).",
    );
    expect(paginasImpresasEnTexto("En (Propedéutico en Lenguaje, p. 14) y manual 2027, p. 14 y (manual 2027, p. 14).")).toBe(
      "En (Propedéutico en Lenguaje, p. 10) y manual 2027, p. 10 y (manual 2027, p. 10).",
    );
    expect(paginasImpresasEnTexto("Explicación (p. 14).\n\nFuente: material del curso (p. 12, p. 14).")).toBe(
      "Explicación (p. 10).\n\nFuente: material del curso (p. 8, p. 10).",
    );
    expect(paginasImpresasEnTexto("Fuente: material del curso (p. 15) y RAE.")).toBe(
      "Fuente: material del curso (p. 11) y RAE.",
    );
  });

  it("no toca citas textuales, referencias bibliográficas ni páginas inexistentes", () => {
    expect(paginasImpresasEnTexto("Escribiste «en la página 15 dice eso», pero la regla está en (p. 14).")).toBe(
      "Escribiste «en la página 15 dice eso», pero la regla está en (p. 10).",
    );
    expect(paginasImpresasEnTexto('Tu frase "según la p. 20" necesita coma (p. 81).')).toBe(
      'Tu frase "según la p. 20" necesita coma (p. 77).',
    );
    expect(paginasImpresasEnTexto("Como señala (Vargas Llosa, 2010, p. 45), el narrador cambia.")).toBe(
      "Como señala (Vargas Llosa, 2010, p. 45), el narrador cambia.",
    );
    expect(paginasImpresasEnTexto("Según Vargas Llosa (2010, p. 45) y Vargas Llosa (2010), p. 45.")).toBe(
      "Según Vargas Llosa (2010, p. 45) y Vargas Llosa (2010), p. 45.",
    );
    expect(paginasImpresasEnTexto("En (RAE, 2010, p. 45) y en (Vargas Llosa, p. 45).")).toBe(
      "En (RAE, 2010, p. 45) y en (Vargas Llosa, p. 45).",
    );
    expect(paginasImpresasEnTexto("Revisa la página 15 de tu ensayo y la p. 12 del libro.")).toBe(
      "Revisa la página 15 de tu ensayo y la p. 12 del libro.",
    );
    expect(paginasImpresasEnTexto("En tu texto falta una tilde en «asi» (p. 12).")).toBe(
      "En tu texto falta una tilde en «asi» (p. 8).",
    );
    expect(paginasImpresasEnTexto("Las páginas (p. 1), (p. 4), (p. 157) y pp. 150–200 no cambian.")).toBe(
      "Las páginas (p. 1), (p. 4), (p. 157) y pp. 150–200 no cambian.",
    );
    expect(paginasImpresasEnTexto("En la página 15 y 10 ejercicios.")).toBe("En la página 11 y 10 ejercicios.");
    expect(paginasImpresasEnTexto("Ver `p. 15` y ```\np. 15\n```.")).toBe("Ver `p. 15` y ```\np. 15\n```.");
  });

  it("en vivo, letra por letra, ningún número visible cambia nunca y al terminar se ve todo", () => {
    const casos: [string, string][] = [
      ["(p. 14).", "(p. 10)."],
      ["La tilde está aquí (p. 14).", "La tilde está aquí (p. 10)."],
      ["Revisa la página 15 de tu ensayo", "Revisa la página 15 de tu ensayo"],
      ["Revisa la página 15 de tu ensayo.", "Revisa la página 15 de tu ensayo."],
      ["Mira la p. 12 del libro", "Mira la p. 12 del libro"],
      ["Mira la p. 12 del libro.", "Mira la p. 12 del libro."],
      ["Rango inválido pp. 150–200 aquí.", "Rango inválido pp. 150–200 aquí."],
      ["Lista inválida (p. 14, p. 157) aquí.", "Lista inválida (p. 14, p. 157) aquí."],
      ['Escribiste "algo (p. 14)" y luego (p. 15).', 'Escribiste "algo (p. 14)" y luego (p. 11).'],
      ['Escribiste "sin cerrar (p. 14).', 'Escribiste "sin cerrar (p. 10).'],
      ["Escribiste «en la p. 15» y luego (p. 14).", "Escribiste «en la p. 15» y luego (p. 10)."],
      ["Ver `codigo (p. 14)` y luego (p. 15).", "Ver `codigo (p. 14)` y luego (p. 11)."],
      ["Ver `sin cerrar (p. 14).", "Ver `sin cerrar (p. 10)."],
      ["Consulta página **14** del manual.", "Consulta página **10** del manual."],
      ["Revisa p. 14 y 15 del manual.", "Revisa p. 10 y 11 del manual."],
    ];
    for (const [entrada, esperado] of casos) {
      verificarLetraPorLetra(entrada, esperado);
    }

    // Al llegar el cierre de paréntesis ya se decide y muestra (sin esperar al final del mensaje).
    expect(paginasImpresasEnTexto("La tilde (p. 14", true)).toBe("La tilde (");
    expect(paginasImpresasEnTexto("La tilde (p. 14)", true)).toBe("La tilde (p. 10)");
    expect(paginasImpresasEnTexto("La tilde (p. 14, p. 1", true)).toBe("La tilde (");
    expect(paginasImpresasEnTexto("La tilde (p. 14, p. 17)", true)).toBe("La tilde (p. 10, p. 13)");
  });

  it("corre en tiempo lineal con 300 000 caracteres y miles de citas en una sola línea", () => {
    const trozo = "Consulta (p. 14) y p. 15 del manual. ";
    const largo = trozo.repeat(Math.ceil(300_000 / trozo.length));
    expect(largo.length).toBeGreaterThanOrEqual(300_000);

    const inicio = performance.now();
    const res = paginasImpresasEnTexto(largo, false);
    const resVivo = paginasImpresasEnTexto(largo, true);
    const ms = performance.now() - inicio;

    expect(ms).toBeLessThan(500);
    expect(res.startsWith("Consulta (p. 10) y p. 11 del manual. ")).toBe(true);
    expect(resVivo.startsWith("Consulta (p. 10) y p. 11 del manual. ")).toBe(true);
  });
});
