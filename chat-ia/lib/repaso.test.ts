import { beforeEach, describe, expect, it, vi } from "vitest";
import type { FilaTema } from "./panel";
import { crearServicio } from "./supabase/servicio";
import {
  armarVistaRepaso,
  cargarRepaso,
  ESCALAS,
  etiquetaPractica,
  filaPractica,
  filaQuiz,
  puntajeQuiz,
  type DatosRepaso,
} from "./repaso";

vi.mock("./supabase/servicio", () => ({ crearServicio: vi.fn() }));

const tema = { id: "coma", nombre: "La coma", bloque: "Puntuación", desde: 10, hasta: 12, claves: ["coma"] };

function filaTema(): FilaTema {
  return { tema, preguntas: 0, alumnos: 0, respuestas: 0, aciertos: 0, tasa: null, fallos: [], pedidos: [] };
}

function vacio(): DatosRepaso {
  return { turnos: [], pruebas: { total: 0, temas: [] }, errores: [], practicas: [], quizzes: [], quizTemas: [], vistos: ["coma"] };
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

describe("Para practicar ahora con quizzes", () => {
  const prueba = (respuestas: number, aciertos: number): FilaTema =>
    ({ ...filaTema(), respuestas, aciertos, tasa: aciertos / respuestas });
  const quiz = (respuestas: number, aciertos: number) => [{ tema, respuestas, aciertos }];
  const armar = (datos: Partial<DatosRepaso>) => armarVistaRepaso({ ...vacio(), ...datos });
  const cuenta = (vista: ReturnType<typeof armar>) =>
    vista.porReforzar.map((fila) => [fila.tema.id, fila.aciertos, fila.respuestas]);

  it("sin pruebas en el chat, recomienda lo fallado en un quiz y no lo acertado", () => {
    expect(cuenta(armar({ quizTemas: quiz(3, 1) }))).toEqual([["coma", 1, 3]]);
    expect(cuenta(armar({ quizTemas: quiz(3, 3) }))).toEqual([]);
  });

  it("suma pruebas y quizzes con los mismos umbrales, sin cambiar la sección de pruebas", () => {
    const una = armar({ pruebas: { total: 1, temas: [prueba(1, 0)] }, quizTemas: quiz(1, 0) });
    expect(cuenta(una)).toEqual([["coma", 0, 2]]);
    expect(una.conPractica).toEqual([prueba(1, 0)]);
    expect(cuenta(armar({ quizTemas: quiz(1, 0) }))).toEqual([]);
    expect(cuenta(armar({ quizTemas: quiz(10, 7) }))).toEqual([]);
    expect(cuenta(armar({ pruebas: { total: 1, temas: [prueba(2, 1)] }, quizTemas: quiz(8, 8) }))).toEqual([]);
  });

  it("si el porcentaje que se muestra llega a 70 %, no lo recomienda", () => {
    const turnos = [{ ...filaTema(), preguntas: 2 }];
    for (const datos of [{ quizTemas: quiz(3, 0.7 + 0.7 + 0.7) }, { quizTemas: quiz(23, 16) },
      { pruebas: { total: 23, temas: [prueba(23, 16)] } }]) {
      const vista = armar({ turnos, ...datos });
      expect(vista.porReforzar).toEqual([]);
      expect(vista.sinPracticar).toEqual([]);
    }
    expect(cuenta(armar({ quizTemas: quiz(16, 11) }))).toEqual([["coma", 11, 16]]); // 68,75 %
  });

  it("un tema por ver no entra por el quiz, pero sigue si ya se recomendaba", () => {
    const porVer = { vistos: [], quizTemas: quiz(3, 0) };
    expect(cuenta(armar(porVer))).toEqual([]);
    expect(cuenta(armar({ ...porVer, pruebas: { total: 1, temas: [prueba(2, 0)] } }))).toEqual([["coma", 0, 5]]);
    expect(cuenta(armar({ ...porVer, turnos: [{ ...filaTema(), preguntas: 2 }] }))).toEqual([["coma", 0, 3]]);
  });

  it("un tema consultado sale una sola vez y deja de ofrecerse si ya lo acertó en un quiz", () => {
    const turnos = [{ ...filaTema(), preguntas: 2 }];
    expect(armar({ turnos }).sinPracticar).toHaveLength(1);
    expect(armar({ turnos, quizTemas: quiz(1, 0) }).sinPracticar).toHaveLength(1);
    expect(armar({ turnos, quizTemas: quiz(1, 0.5) }).sinPracticar).toHaveLength(1);
    expect(armar({ turnos, quizTemas: quiz(1, 1) }).sinPracticar).toEqual([]);
    const fallado = armar({ turnos, quizTemas: quiz(2, 0) });
    expect(fallado.sinPracticar).toEqual([]);
    expect(fallado.porReforzar).toHaveLength(1);
  });
});

describe("cargarRepaso", () => {
  const consulta = (respuesta: unknown, filtros: unknown[][] = []) => {
    const paso: Record<string, unknown> = {
      then: (ok: (valor: unknown) => unknown) => Promise.resolve(respuesta).then(ok),
    };
    for (const metodo of ["select", "order", "limit"]) paso[metodo] = () => paso;
    paso.eq = (...filtro: unknown[]) => { filtros.push(filtro); return paso; };
    return paso;
  };
  const cliente = {
    from: () => consulta({ data: [], error: null }),
    rpc: () => consulta({ data: [], error: null }),
  } as unknown as Parameters<typeof cargarRepaso>[0];
  const servicio = (respuesta: unknown, filtros?: unknown[][]) =>
    vi.mocked(crearServicio).mockReturnValue({ from: () => consulta(respuesta, filtros) } as never);

  beforeEach(() => {
    vi.useFakeTimers({ now: new Date("2027-02-18T17:00:00Z"), toFake: ["Date"] });
    vi.spyOn(console, "error").mockImplementation(() => {});
    return () => { vi.useRealTimers(); vi.restoreAllMocks(); };
  });

  it("lleva los fallos del quiz guardado del alumno a las recomendaciones, aunque otro intento sea ilegible", async () => {
    const filtros: unknown[][] = [];
    const estado = {
      entregado: true,
      respuestas: { a: { 0: "x" }, b: { 0: "x" } },
      resultados: ["a", "b"].map((id) => ({ id, tema: "coma", puntos: 0, maximo: 1 })),
    };
    servicio({ data: [
      { id: "q0", titulo: "Viejo", terminado: true, estado: "ilegible" },
      { id: "q1", titulo: "Quiz", terminado: true, estado },
    ], error: null }, filtros);
    const vista = armarVistaRepaso(await cargarRepaso(cliente, "alumno-1"));
    expect(filtros).toEqual([["user_id", "alumno-1"]]);
    expect(vista.quizzes).toHaveLength(2);
    expect(vista.porReforzar.map((fila) => fila.tema.id)).toEqual(["coma"]);
  });

  it("si falla la lectura de quizzes, lo demás se carga", async () => {
    servicio({ data: null, error: { code: "500" } });
    const vista = armarVistaRepaso(await cargarRepaso(cliente, "alumno-1"));
    expect(vista.fallos).toEqual({ turnos: false, pruebas: false, practicas: false, quizzes: true, errores: false });
    expect(vista.porReforzar).toEqual([]);
  });
});
