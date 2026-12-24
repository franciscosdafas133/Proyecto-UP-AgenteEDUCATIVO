import { describe, expect, it } from "vitest";
import calendario from "./calendario-2027-0.json";
import { inicioDe } from "./inicio";
import { canalPedido } from "./intencion";
import { temaDeTexto, temaPorId } from "./temas";

const DIAS = Array.from({ length: 70 }, (_, i) => new Date(Date.UTC(2026, 11, 20 + i)).toISOString().slice(0, 10));

describe("inicioDe", () => {
  it("el 4/1 muestra estructura del texto", () => {
    expect(inicioDe("2027-01-04")).toEqual({
      fecha: "2027-01-04",
      titulo: "Semana 1 · del 4 al 10 de enero",
      hoy: ["Estructura del texto"],
      semana: ["Estructura del texto", "Reglas de tildes, diptongos, hiatos y triptongos", "Ortografía 1 (tarea)",
        "Tilde diacrítica y palabras compuestas", "Sustantivo", "Clases de adjetivos", "Ortografía 2 (tarea)", "Análisis de texto"],
      evaluacion: "Práctica calificada 1 · miércoles 13 de enero",
      preguntas: ["¿Cómo se separan las oraciones dentro de un párrafo?"],
      tema: "estructura",
    });
  });

  it("el 11/1 muestra la semana 2", () => {
    expect(inicioDe("2027-01-11")).toEqual({
      fecha: "2027-01-11",
      titulo: "Semana 2 · del 11 al 17 de enero",
      hoy: ["Grados del adjetivo", "Artículo"],
      semana: ["Grados del adjetivo", "Artículo", "Adverbio", "Pronombre"],
      evaluacion: "Práctica calificada 1 · miércoles 13 de enero",
      preguntas: ["¿Por qué se usa el artículo «el» en «el arma»?", "¿Cuáles son los grados del adjetivo?"],
      tema: "articulo",
    });
  });

  it("el 21/1, víspera del parcial, muestra verbos irregulares", () => {
    expect(inicioDe("2027-01-21")).toEqual({
      fecha: "2027-01-21",
      titulo: "Semana 3 · del 18 al 24 de enero",
      hoy: ["Verbos irregulares", "Análisis de texto"],
      semana: ["Pronombre", "Accidentes del verbo", "Verbos irregulares", "Análisis de texto"],
      evaluacion: "Examen parcial · viernes 22 de enero",
      preguntas: ["¿Cómo sé si un verbo es irregular?", "¿Cuáles son los accidentes gramaticales del verbo?", "¿Qué clases de pronombres hay?"],
      tema: "verbo",
    });
  });

  it("el 16/2, sin temas nuevos, sugiere los últimos dictados", () => {
    expect(inicioDe("2027-02-16")).toEqual({
      fecha: "2027-02-16",
      titulo: "Semana 7 · del 15 al 17 de febrero",
      hoy: ["Sin tema nuevo"],
      semana: ["Repaso general"],
      evaluacion: "Examen final · miércoles 17 de febrero",
      preguntas: ["¿Cómo paso una oración a voz pasiva?", "¿Qué es el predicativo objetivo?", "¿Qué es el predicativo subjetivo?"],
      tema: "voz-pasiva",
    });
  });

  it("antes del curso no sugiere temas y después invita a repasar", () => {
    expect(inicioDe("2027-01-03")).toEqual({
      fecha: "2027-01-03",
      titulo: "Las clases empiezan el lunes 4 de enero", hoy: [], semana: [],
      evaluacion: "Práctica calificada 1 · miércoles 13 de enero", preguntas: [], tema: null,
    });
    expect(inicioDe("2027-02-18")).toMatchObject({
      titulo: "El curso terminó. Puedes seguir repasando.", hoy: [], semana: [], evaluacion: null, tema: "voz-pasiva",
    });
    expect(inicioDe("2027-02-18").preguntas).toHaveLength(3);
  });

  it("dice qué pasa hoy en un día sin clase, un domingo, una evaluación y el repaso", () => {
    expect(inicioDe("2027-01-08").hoy).toEqual(["No hay clase"]);
    expect(inicioDe("2027-01-10").hoy).toEqual(["No hay clase"]);
    expect(inicioDe("2027-01-22")).toMatchObject({ hoy: ["Examen parcial"], evaluacion: "Examen parcial · hoy" });
    expect(inicioDe("2027-02-15").hoy).toEqual(["Repaso general"]);
  });

  it("cada día sugiere solo lo que ya se empezó a dictar, y el quiz solo temas dictados enteros", () => {
    for (const dia of DIAS) {
      const { preguntas, tema } = inicioDe(dia);
      for (const pregunta of preguntas) {
        // La pregunta va al tutor, no abre otra cosa, y EDÜKA reconoce su tema.
        expect(canalPedido(pregunta), pregunta).toBeNull();
        const suyo = temaDeTexto(pregunta)?.id;
        expect(calendario.contenidos.some((c) => c.tema === suyo && c.clases[0] <= dia), `${dia} ${pregunta}`).toBe(true);
      }
      if (!tema) continue;
      expect(temaPorId(tema), tema).toBeDefined();
      expect(calendario.contenidos.filter((c) => c.tema === tema).flatMap((c) => c.clases).every((c) => c <= dia), dia).toBe(true);
    }
  });

  it("todo contenido con clase tiene su pregunta y ninguno sale con el nombre interno", () => {
    const preguntas = new Set(DIAS.flatMap((dia) => inicioDe(dia).preguntas));
    expect(preguntas.size).toBe(calendario.contenidos.filter((c) => !("tarea" in c)).length);
    for (const nombre of DIAS.flatMap((dia) => inicioDe(dia).semana)) expect(nombre).toMatch(/^\p{Lu}/u);
    for (const { evaluacion } of DIAS.map(inicioDe)) if (evaluacion) expect(evaluacion).toMatch(/^\p{Lu}/u);
  });
});
