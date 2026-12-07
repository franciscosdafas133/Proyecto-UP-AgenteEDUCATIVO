import { describe, expect, it } from "vitest";
import type { FilaTema } from "./panel";
import {
  armarVistaRepaso,
  ESCALAS,
  etiquetaPractica,
  filaPractica,
  filaQuiz,
  puntajeQuiz,
  type DatosRepaso,
} from "./repaso";

const tema = { id: "coma", nombre: "La coma", bloque: "Puntuación", desde: 10, hasta: 12, claves: ["coma"] };

function filaTema(): FilaTema {
  return { tema, preguntas: 0, alumnos: 0, respuestas: 0, aciertos: 0, tasa: null, fallos: [], pedidos: [] };
}

function vacio(): DatosRepaso {
  return { turnos: [], pruebas: { total: 0, temas: [] }, errores: [], practicas: [], quizzes: [] };
}

describe("Tu repaso", () => {
  it("con solo una práctica y un quiz no muestra el vacío", () => {
    const vista = armarVistaRepaso({
      ...vacio(),
      practicas: [{ id: "p1", tema: "coma", terminado: false, avance: "En curso · caso 1" }],
      quizzes: [{ id: "q1", titulo: "Acentuación", terminado: true, puntaje: "8 / 10 puntos" }],
    });
    expect(vista.vacio).toBe(false);
    expect(vista.practicas).toHaveLength(1);
    expect(vista.quizzes).toHaveLength(1);
    expect(vista.fallos.practicas).toBe(false);
    expect(vista.fallos.quizzes).toBe(false);
  });

  it("un fallo de quizzes marca esa sección y conserva práctica y errores", () => {
    const vista = armarVistaRepaso({
      ...vacio(),
      errores: [{ turno_id: "t1", texto: "Los libro", tipo_error: "concordancia", detalle: null }],
      practicas: [{ id: "p1", tema: "coma", terminado: true, avance: "Terminada" }],
      quizzes: null,
    });
    expect(vista.vacio).toBe(false);
    expect(vista.fallos.quizzes).toBe(true);
    expect(vista.fallos.practicas).toBe(false);
    expect(vista.fallos.errores).toBe(false);
    expect(vista.practicas.map((fila) => fila.id)).toEqual(["p1"]);
    expect(vista.confirmados.map((fila) => fila.turno_id)).toEqual(["t1"]);
    expect(vista.quizzes).toEqual([]);
  });

  it("los errores confirmados evitan el estado vacío aunque no haya temas ni pruebas", () => {
    const vista = armarVistaRepaso({
      ...vacio(),
      errores: [{ turno_id: "t1", texto: "hola", tipo_error: "tilde", detalle: "aguda" }],
    });
    expect(vista.vacio).toBe(false);
    expect(vista.confirmados).toHaveLength(1);
  });

  it("sin actividad en ninguna fuente sí está vacío", () => {
    expect(armarVistaRepaso(vacio()).vacio).toBe(true);
  });

  it("distingue la escala y no copia la clave del ejercicio", () => {
    expect(new Set(Object.values(ESCALAS)).size).toBe(3);
    const practica = filaPractica({
      id: "p1",
      tema: "coma",
      terminado: false,
      estado: { caso: 1, ideas: [{ idea: "CLAVE-PRACTICA" }] },
    });
    expect(practica.avance).toBe("En curso · caso 2");
    expect(etiquetaPractica(true, { caso: 3 })).toBe("Terminada");
    expect(JSON.stringify(practica)).not.toContain("CLAVE-PRACTICA");

    const quiz = filaQuiz({
      id: "q1",
      titulo: "Quiz",
      terminado: true,
      estado: { resultados: [{ puntos: 8, maximo: 10, clave: "CLAVE-QUIZ" }], vistas: [{ correcta: "CLAVE-QUIZ" }] },
    });
    expect(quiz.puntaje).toBe(puntajeQuiz([{ puntos: 8, maximo: 10 }]));
    expect(quiz.puntaje).toMatch(/8 \/ 10 puntos/);
    expect(JSON.stringify(quiz)).not.toContain("CLAVE-QUIZ");
    expect(filaQuiz({ id: "q2", titulo: "Quiz", terminado: false, estado: {} }).puntaje).toBe("Sin calificar");
    expect(puntajeQuiz([])).toBe("Puntaje no disponible");
  });

  it("un fallo de temas no borra la práctica ya cargada", () => {
    const vista = armarVistaRepaso({
      ...vacio(),
      turnos: null,
      practicas: [{ id: "p1", tema: "sujeto", terminado: false, avance: "En curso" }],
    });
    expect(vista.fallos.turnos).toBe(true);
    expect(vista.temas).toEqual([]);
    expect(vista.practicas).toHaveLength(1);
    expect(vista.vacio).toBe(false);
    expect(filaTema().tema.id).toBe("coma");
  });
});
