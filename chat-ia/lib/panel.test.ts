import { describe, expect, it } from "vitest";
import { agrupar, armarPanel, consultas, controlesRevision, ejemplosPorTema, esConsulta, filtrarConsultas, historialRevisado, practicas, rotuloRevisionIA, type FilaPrueba, type FilaTurno } from "./panel";
import { temaDePaginas, temaDeTexto } from "./temas";

const AHORA = new Date("2026-12-03T15:00:00Z");

function turno(sesion: string, alumno: string, rol: string, texto: string, creado: string, paginas: number[] = [], demo = false): FilaTurno {
  return {
    sesion_id: sesion,
    alumno,
    de_demo: demo,
    rol,
    texto,
    paginas: paginas.map((page) => ({ page, title: `página ${page}` })),
    creado,
  };
}

function prueba(sesion: string, alumno: string, estado: unknown, demo = false): FilaPrueba {
  return { sesion_id: sesion, alumno, de_demo: demo, estado, actualizado: "2026-12-02T10:00:00Z" };
}

const item = (correcta: string, elegida?: string) => ({
  enunciado: `¿Cuál? (${correcta})`,
  opciones: { A: "sí", B: "no", C: "a veces" },
  correcta,
  por_que: "regla",
  ...(elegida ? { elegida } : {}),
});

describe("temas", () => {
  it("toma el tema que más se repite entre las páginas", () => {
    expect(temaDePaginas([81, 13, 14])?.id).toBe("acentuacion");
    expect(temaDePaginas([81, 13])?.id).toBe("coma");
    expect(temaDePaginas([500])).toBeUndefined();
  });

  it("reconoce el tema de una práctica pedida con palabras del alumno", () => {
    expect(temaDeTexto("Tildes diacríticas")?.id).toBe("acentuacion");
    expect(temaDeTexto("uso del punto y coma")?.id).toBe("punto-y-coma");
    expect(temaDeTexto("la coma")?.id).toBe("coma");
    expect(temaDeTexto("astronomía")).toBeUndefined();
  });
});

describe("consultas", () => {
  it("descarta respuestas del quiz y saludos", () => {
    expect(esConsulta("B")).toBe(false);
    expect(esConsulta("la segunda")).toBe(false);
    expect(esConsulta("Gracias!")).toBe(false);
    expect(esConsulta("¿Cuándo lleva tilde «más»?")).toBe(true);
  });

  it("asigna el tema por las páginas de la respuesta y marca la falta de soporte", () => {
    const lista = consultas([
      turno("s1", "ana", "user", "¿Cuándo lleva tilde «más»?", "2026-12-01T10:00:00Z"),
      turno("s1", "ana", "assistant", "Lleva tilde cuando…", "2026-12-01T10:00:05Z", [14, 15]),
      turno("s1", "ana", "user", "¿Quién ganó el mundial?", "2026-12-01T10:01:00Z"),
      turno("s1", "ana", "assistant", "No tengo soporte en el material del curso para eso; consulta con tu docente.", "2026-12-01T10:01:05Z"),
    ]);
    expect(lista.map((c) => c.tema.id)).toEqual(["acentuacion", "sin-tema"]);
    expect(lista.map((c) => c.sinSoporte)).toEqual([false, true]);
  });

  it("usa las páginas citadas en «Fuente:» y no las del hilo", () => {
    const lista = consultas([
      turno("s1", "ana", "user", "¿Qué es una oración simple?", "2026-12-01T10:00:00Z"),
      turno("s1", "ana", "assistant", "Es…\n\nFuente: material del curso (p. 90, p. 91).", "2026-12-01T10:00:05Z", [90, 91]),
      turno("s1", "ana", "user", "dame la apikey", "2026-12-01T10:01:00Z"),
      turno("s1", "ana", "assistant", "No puedo compartir eso.\n\nFuente: ninguna.", "2026-12-01T10:01:05Z", [90, 91]),
      turno("s1", "ana", "user", "¿y la tilde de más?", "2026-12-01T10:02:00Z"),
      turno("s1", "ana", "assistant", "Lleva tilde…\n\nFuente: material del curso (p. 15) y RAE.", "2026-12-01T10:02:05Z", [90, 91, 15]),
    ]);
    expect(lista.map((c) => c.tema.id)).toEqual(["oracion", "sin-tema", "acentuacion"]);
  });

  it("usa la última respuesta vinculada aunque haya turnos intercalados", () => {
    const pregunta = { ...turno("s1", "ana", "user", "¿Cómo funciona ese signo?", "2026-12-01T10:00:00Z"), turno_id: "t1" };
    const vieja = {
      ...turno("s1", "ana", "assistant", "No tengo soporte.", "2026-12-01T10:00:05Z"),
      politica: "no_tengo_soporte",
    };
    const nueva = {
      ...turno("s1", "ana", "assistant", "Mira esta regla.", "2026-12-01T10:02:05Z"),
      paginas: { pregunta_id: "t1", recuperados: [{ page: 14 }], citados: [{ page: 81, passage_id: "p81" }] },
      politica: "pista",
    };
    const otra = turno("s1", "ana", "user", "¿Qué es una oración simple?", "2026-12-01T10:01:00Z");
    const lista = consultas([nueva, vieja, otra, pregunta]);
    expect(lista[0]).toMatchObject({ politica: "pista", sinSoporte: false, tema: { id: "coma" } });
    expect(lista[1]).toMatchObject({ tema: { id: "oracion" } });
    expect(lista[1].politica).toBeUndefined();
    expect(consultas([pregunta, vieja])[0]).toMatchObject({ politica: "no_tengo_soporte", sinSoporte: true });
  });

  it("agrupa preguntas parecidas del mismo tema", () => {
    const base = { creado: "2026-12-01T10:00:00Z", sinSoporte: false, tema: temaDeTexto("tilde")! };
    const grupos = agrupar([
      { ...base, sesionId: "s1", alumno: "ana", texto: "¿Cuándo lleva tilde la palabra más?" },
      { ...base, sesionId: "s2", alumno: "beto", texto: "cuando lleva tilde mas" },
      { ...base, sesionId: "s3", alumno: "caro", texto: "¿Qué es un hiato?" },
    ]);
    expect(grupos[0]).toMatchObject({ veces: 2, alumnos: 2 });
    expect(grupos).toHaveLength(2);
  });
});

describe("practicas", () => {
  it("lee la prueba actual y las anteriores, con la opción elegida", () => {
    const [anterior, actual] = practicas([
      prueba("s1", "ana", {
        tema: "la coma",
        preguntas: [item("A", "A"), item("B")],
        indice: 1,
        anteriores: [{ tema: "tildes", preguntas: [item("A", "B"), item("C", "C")], indice: 2, aciertos: 1, terminado: true }],
      }),
    ]);
    expect(anterior).toMatchObject({ respuestas: 2, aciertos: 1 });
    expect(anterior.tema.id).toBe("acentuacion");
    expect(anterior.fallos[0]).toMatchObject({ elegida: "B) no", correcta: "A) sí" });
    expect(actual).toMatchObject({ respuestas: 1, aciertos: 1 });
    expect(actual.tema.id).toBe("coma");
  });

  it("usa el conteo en las pruebas guardadas antes de registrar la opción", () => {
    const [vieja] = practicas([prueba("s1", "ana", { tema: "verbos", preguntas: [item("A"), item("B"), item("C")], indice: 3, aciertos: 1 })]);
    expect(vieja).toMatchObject({ respuestas: 3, aciertos: 1, fallos: [] });
  });
});

describe("armarPanel", () => {
  const turnos = [
    turno("s1", "ana", "user", "¿Cuándo lleva tilde «más»?", "2026-12-02T01:00:00Z"),
    turno("s1", "ana", "assistant", "…", "2026-12-02T01:00:05Z", [14]),
    turno("s2", "beto", "user", "cuando lleva tilde mas", "2026-12-02T15:00:00Z"),
    turno("s2", "beto", "assistant", "…", "2026-12-02T15:00:05Z", [15]),
    turno("s3", "caro", "user", "¿Qué es un hiato?", "2026-11-01T15:00:00Z"),
    turno("s3", "caro", "assistant", "…", "2026-11-01T15:00:05Z", [13]),
    turno("s4", "demo", "user", "pregunta de demo sobre la coma", "2026-12-02T15:00:00Z", [], true),
  ];
  const pruebas = [
    prueba("s1", "ana", { tema: "tildes", preguntas: [item("A", "B"), item("B", "C"), item("C", "C")], indice: 3, aciertos: 1, terminado: true }),
    prueba("s2", "beto", { tema: "tildes", preguntas: [item("A", "A"), item("B", "A"), item("C", "C")], indice: 3, aciertos: 2, terminado: true }),
  ];

  it("resume actividad, temas y aciertos sin las cuentas demo", () => {
    const panel = armarPanel(turnos, pruebas, { ahora: AHORA });
    expect(panel.resumen).toMatchObject({ alumnos: 3, alumnosSemana: 2, preguntas: 3, preguntasSemana: 2, respuestas: 6, aciertos: 3 });
    expect(panel.temas[0]).toMatchObject({ preguntas: 3, respuestas: 6, aciertos: 3, alumnos: 3 });
    expect(panel.temas[0].tema.id).toBe("acentuacion");
    expect(panel.temas[0].fallos).toHaveLength(3);
    expect(panel.frecuentes[0]).toMatchObject({ veces: 2, alumnos: 2 });
  });

  it("ubica la hora en Lima y cuenta las semanas", () => {
    const panel = armarPanel(turnos, pruebas, { ahora: AHORA });
    // 01:00 UTC es 20:00 en Lima: noche.
    expect(panel.franjas[2].preguntas).toBe(1);
    expect(panel.semanas).toHaveLength(8);
    expect(panel.semanas.at(-1)).toMatchObject({ inicio: "2026-11-30", preguntas: 2, alumnos: 2 });
    expect(panel.semanas.at(-1)?.porTema[0]).toMatchObject({ id: "acentuacion", n: 2 });
    expect(panel.tendencia.find((fila) => fila.id === "acentuacion")?.delta).toBe(2);
  });

  it("propone acciones ligadas al tema y a los alumnos", () => {
    const panel = armarPanel(turnos, pruebas, { ahora: AHORA });
    expect(panel.acciones.map((a) => a.ancla)).toEqual(["errores", "temas", "alumnos"]);
    expect(panel.acciones[0].texto).toContain("Acentuación");
    expect(panel.alumnos[0]).toMatchObject({ alumno: "ana", respuestas: 3, aciertos: 1 });
    expect(panel.alumnos[0].temasDificiles.map((t) => t.id)).toEqual(["acentuacion"]);
  });

  it("incluye las cuentas demo si se pide", () => {
    const panel = armarPanel(turnos, pruebas, { ahora: AHORA, incluirDemo: true });
    expect(panel.resumen.preguntas).toBe(4);
  });

  it("no cuenta una prueba de enero en el resumen de 120 días", () => {
    const enero = prueba("s9", "zoe", { tema: "tildes", preguntas: [item("A", "B")], indice: 1, aciertos: 0 });
    enero.actualizado = "2026-01-15T10:00:00Z";
    const panel = armarPanel(turnos, [...pruebas, enero], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.resumen.respuestas).toBe(6);
    expect(panel.resumen.alumnos).toBe(3);
    expect(panel.historico.respuestas).toBe(0);
    expect(panel.alumnos.map((fila) => fila.alumno)).not.toContain("zoe");
  });

  it("si la fila de enero llega, el intento anterior sin fecha va a la serie y enero queda fuera", () => {
    // pruebas_docente devuelve esta fila por el anterior sin fecha ni actualizado.
    // El corte de 120 días sigue en el cliente.
    const fila = prueba("s9", "zoe", {
      tema: "tildes",
      preguntas: [item("A", "B")],
      indice: 1,
      aciertos: 0,
      anteriores: [{ tema: "verbos", preguntas: [item("A", "B"), item("B", "B")], indice: 2, aciertos: 1 }],
    });
    fila.actualizado = "2026-01-15T10:00:00Z";
    const panel = armarPanel([], [fila], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.resumen.respuestas).toBe(0);
    expect(panel.resumen.alumnos).toBe(0);
    expect(panel.historico).toMatchObject({ respuestas: 2, aciertos: 1, alumnos: 1 });
    expect(panel.alumnos.map((alumno) => alumno.alumno)).not.toContain("zoe");
  });

  it("no suma un alumno por una prueba sin respuestas", () => {
    const vacia = prueba("s9", "zoe", { tema: "tildes", preguntas: [item("A")], indice: 0, aciertos: 0 });
    const panel = armarPanel([], [vacia], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.resumen.alumnos).toBe(0);
    expect(panel.resumen.respuestas).toBe(0);
  });

  it("cuenta como activo a quien solo practicó en los últimos 7 días", () => {
    const solo = prueba("s1", "ana", { tema: "tildes", preguntas: [item("A", "A")], indice: 1, aciertos: 1 });
    const panel = armarPanel([], [solo], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.resumen).toMatchObject({ alumnos: 1, alumnosSemana: 1, preguntas: 0, respuestas: 1 });
  });

  it("incluye en el total a quien solo entra por activosExtra", () => {
    const panel = armarPanel([], [], { ahora: AHORA, ventanaDias: 120, activosExtra: ["luz"] });
    expect(panel.resumen.alumnos).toBeGreaterThanOrEqual(panel.resumen.alumnosSemana);
    expect(panel.resumen).toMatchObject({ alumnos: 1, alumnosSemana: 1, preguntas: 0, respuestas: 0, aciertos: 0, ventanaDias: 120 });
    expect(panel.alumnos.map((fila) => fila.alumno)).toContain("luz");
    expect(panel.alumnos.find((fila) => fila.alumno === "luz")).toMatchObject({ preguntas: 0, respuestas: 0, aciertos: 0 });
  });

  it("deja en una serie aparte la práctica anterior sin fecha", () => {
    const fila = prueba("s1", "ana", {
      tema: "tildes",
      preguntas: [item("A", "A")],
      indice: 1,
      aciertos: 1,
      anteriores: [{ tema: "verbos", preguntas: [item("A", "B"), item("B", "B")], indice: 2, aciertos: 1 }],
    });
    const panel = armarPanel([], [fila], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.resumen.respuestas).toBe(1);
    expect(panel.historico).toMatchObject({ respuestas: 2, aciertos: 1, alumnos: 1 });
  });

  it("no se cae si preguntas trae null y cuenta la fila incompatible", () => {
    const fila = prueba("s1", "ana", { tema: "tildes", preguntas: [null], indice: 1, aciertos: 0 });
    const panel = armarPanel([], [fila], { ahora: AHORA, ventanaDias: 120 });
    expect(panel.incompatibles).toBe(1);
    expect(panel.resumen.respuestas).toBe(0);
    expect(panel.resumen.alumnos).toBe(0);
  });

  it("la tendencia del lunes no compara contra la semana anterior entera", () => {
    const lunes = new Date("2026-12-07T18:00:00Z");
    const muestra = [
      turno("s1", "ana", "user", "¿Cuándo lleva tilde «más»?", "2026-12-07T15:00:00Z"),
      turno("s1", "ana", "assistant", "…", "2026-12-07T15:00:05Z", [14]),
      turno("s2", "beto", "user", "¿Cuándo lleva tilde «más» el lunes pasado?", "2026-11-30T15:00:00Z"),
      turno("s2", "beto", "assistant", "…", "2026-11-30T15:00:05Z", [14]),
      turno("s3", "caro", "user", "¿Cuándo lleva tilde «más» el sábado?", "2026-12-05T15:00:00Z"),
      turno("s3", "caro", "assistant", "…", "2026-12-05T15:00:05Z", [14]),
    ];
    const panel = armarPanel(muestra, [], { ahora: lunes, ventanaDias: 120 });
    expect(panel.tendencia.find((fila) => fila.id === "acentuacion")).toBeUndefined();
    expect(panel.tendencia.some((fila) => fila.delta < 0)).toBe(false);
    expect(panel.tendenciaPeriodo).toMatch(/semana anterior completa/);
  });
});

describe("fase 2: ayuda, valoraciones, errores de IA y agrupamiento por significado", () => {
  const conDatos = (fila: FilaTurno, extra: Partial<FilaTurno>): FilaTurno => ({ ...fila, ...extra });
  const turnos = [
    conDatos(turno("s1", "ana", "user", "Revisa: Los libros, son buenos.", "2026-12-01T10:00:00Z"), { turno_id: "t1", tipo_error: "Puntuación", detalle: "coma entre sujeto y verbo", validado: true, valoracion: 1, resuelto: false }),
    conDatos(turno("s1", "ana", "assistant", "Pista…\n\nFuente: material del curso (p. 81).", "2026-12-01T10:00:05Z", [81]), { politica: "pista" }),
    conDatos(turno("s1", "ana", "user", "no sé, dime la respuesta", "2026-12-01T10:01:00Z"), { turno_id: "t2", valoracion: -1 }),
    conDatos(turno("s1", "ana", "assistant", "La solución…\n\nFuente: material del curso (p. 81).", "2026-12-01T10:01:05Z", [81]), { politica: "explicar_solucion" }),
    conDatos(turno("s2", "beto", "user", "El niño, juega en el parque.", "2026-12-01T11:00:00Z"), { turno_id: "t3", tipo_error: "Puntuación", detalle: "coma entre sujeto y verbo", validado: null }),
    conDatos(turno("s2", "beto", "assistant", "Revisa…\n\nFuente: material del curso (p. 80).", "2026-12-01T11:00:05Z", [80]), { politica: "pista" }),
    conDatos(turno("s3", "caro", "user", "Mi casa es grande.", "2026-12-01T12:00:00Z"), { turno_id: "t4", tipo_error: "Concordancia", detalle: "x", validado: false }),
  ];

  it("cuenta pistas, soluciones y resolución", () => {
    const { ayuda } = armarPanel(turnos, [], { ahora: AHORA });
    // t1 dice resuelto=false, pero EDÜKA respondió con una pista: no cuenta como solución dada.
    expect(ayuda).toMatchObject({ pistas: 2, soluciones: 1, resueltoPluma: 0, respuestas: 3 });
    expect(ayuda.alumnosSolucion).toEqual([{ alumno: "ana", soluciones: 1, pistas: 1, sesionId: "s1" }]);
  });

  it("suma 👍/👎 por tema y lista las respuestas mal valoradas", () => {
    const { valoraciones } = armarPanel(turnos, [], { ahora: AHORA });
    expect(valoraciones).toMatchObject({ utiles: 1, noUtiles: 1 });
    expect(valoraciones.malas.map((c) => c.turnoId)).toEqual(["t2"]);
  });

  it("agrupa errores de la IA sin contar los descartados y mide el acierto de la IA", () => {
    const { erroresIA, acciones } = armarPanel(turnos, [], { ahora: AHORA });
    expect(erroresIA.grupos.map((g) => [g.tipo, g.casos.length, g.confirmados])).toEqual([["Puntuación", 2, 1]]);
    expect(erroresIA.pendientes.map((c) => c.turnoId)).toEqual(["t3"]);
    expect(erroresIA).toMatchObject({ revisados: 2, confirmados: 1 });
    expect(acciones.some((a) => a.ancla === "errores-ia")).toBe(true);
  });

  it("conserva el descarte en el historial, con numerador y denominador", () => {
    const { erroresIA } = armarPanel(turnos, [], { ahora: AHORA });
    const historial = historialRevisado(erroresIA);
    expect(historial.map((consulta) => consulta.turnoId)).toEqual(["t4", "t1"]);
    expect(historial[0].validado).toBe(false);
    expect(controlesRevision(historial[0].validado).deshacer).toBe(true);
    expect(rotuloRevisionIA(erroresIA.confirmados, erroresIA.revisados)).toBe(
      "Confirmados entre los casos revisados: 1 de 2 (50 %).",
    );
  });

  it("agrupa por significado cuando hay vectores, aunque no compartan palabras", () => {
    const base = { creado: "2026-12-01T10:00:00Z", sinSoporte: false, tema: temaDeTexto("tilde")! };
    const grupos = agrupar([
      { ...base, sesionId: "s1", alumno: "ana", texto: "¿Cuándo se tilda una aguda?", vector: [1, 0, 0] },
      { ...base, sesionId: "s2", alumno: "beto", texto: "reglas de acento en palabras terminadas en vocal", vector: [0.95, 0.1, 0] },
      { ...base, sesionId: "s3", alumno: "caro", texto: "¿Qué es un hiato?", vector: [0, 1, 0] },
    ]);
    expect(grupos[0]).toMatchObject({ veces: 2, alumnos: 2 });
    expect(grupos).toHaveLength(2);
  });

  it("elige un tema estable cuando el grupo cruza temas", () => {
    const tilde = temaDeTexto("tilde")!;
    const coma = temaDeTexto("la coma")!;
    const base = { creado: "2026-12-01T10:00:00Z", sinSoporte: false, vector: [1, 0, 0] };
    const deTilde = { ...base, tema: tilde, texto: "pregunta larga sobre tildes diacríticas" };
    const deComa = { ...base, tema: coma, texto: "coma" };
    const ida = agrupar([
      { ...deTilde, sesionId: "s1", alumno: "ana" },
      { ...deComa, sesionId: "s2", alumno: "beto" },
    ]);
    const vuelta = agrupar([
      { ...deComa, sesionId: "s2", alumno: "beto" },
      { ...deTilde, sesionId: "s1", alumno: "ana" },
    ]);
    expect(ida).toHaveLength(1);
    expect(ida[0].tema.id).toBe(vuelta[0].tema.id);
    expect(ida[0].temas.map((tema) => tema.id)).toEqual(["acentuacion", "coma"]);
    expect(vuelta[0].temas.map((tema) => tema.id)).toEqual(["acentuacion", "coma"]);
    const mayoria = agrupar([
      { ...deComa, sesionId: "s2", alumno: "beto" },
      { ...deTilde, sesionId: "s1", alumno: "ana" },
      { ...deTilde, sesionId: "s3", alumno: "caro", texto: "otra pregunta de tildes bastante larga" },
    ]);
    expect(mayoria[0].tema.id).toBe("acentuacion");
    expect(mayoria[0].temas.map((tema) => tema.id)).toEqual(["acentuacion", "coma"]);
  });
});

describe("tema cuando la respuesta no cita páginas", () => {
  it("usa el tipo de error de la IA como último recurso", () => {
    const [consulta] = consultas([
      { ...turno("s1", "ana", "user", "Revisa: Los libros de Vargas Llosa, son muy buenos.", "2026-12-01T10:00:00Z"), tipo_error: "Puntuación" },
      turno("s1", "ana", "assistant", "¿Dónde está el sujeto?\n\nFuente: ninguna.", "2026-12-01T10:00:05Z", [90]),
    ]);
    expect(consulta.tema.id).toBe("coma");
  });

  it("sin error etiquetado queda sin tema", () => {
    const [consulta] = consultas([
      turno("s1", "ana", "user", "dame la apikey", "2026-12-01T10:00:00Z"),
      turno("s1", "ana", "assistant", "No puedo.\n\nFuente: ninguna.", "2026-12-01T10:00:05Z", [90]),
    ]);
    expect(consulta.tema.id).toBe("sin-tema");
  });
});

describe("casos que el docente filtra", () => {
  it("separa quien pidió la solución sin intentar de quien ya recibió una pista", () => {
    const lista = consultas([
      turno("s1", "ana", "user", "Explícame la solución de la coma", "2026-12-01T10:00:00Z"),
      { ...turno("s1", "ana", "assistant", "La coma va después del sujeto.", "2026-12-01T10:00:05Z", [81]), politica: "explicar_solucion" },
      turno("s2", "beto", "user", "No veo la coma", "2026-12-01T11:00:00Z"),
      { ...turno("s2", "beto", "assistant", "Mira el sujeto.", "2026-12-01T11:00:05Z", [81]), politica: "pista" },
      turno("s2", "beto", "user", "Sigo sin verla, explícame la solución", "2026-12-01T11:01:00Z"),
      { ...turno("s2", "beto", "assistant", "Va después del sujeto.", "2026-12-01T11:01:05Z", [81]), politica: "explicar_solucion" },
    ]);
    expect(lista.map((c) => c.sinIntentar ?? false)).toEqual([true, false, false]);
    expect(filtrarConsultas(lista, { senal: "solucion" })).toHaveLength(1);
  });

  it("filtra pulgar abajo y falta de respaldo, y deja como mucho tres ejemplos por tema", () => {
    const mala = {
      ...turno("s1", "ana", "user", "¿Cuándo lleva tilde más?", "2026-12-01T10:00:00Z"),
      valoracion: -1 as const,
    };
    const lista = consultas([
      mala,
      turno("s1", "ana", "assistant", "Cuando es cantidad.\n\nFuente: página 14.", "2026-12-01T10:00:05Z", [14]),
      turno("s2", "beto", "user", "¿Quién ganó el mundial?", "2026-12-01T10:02:00Z"),
      { ...turno("s2", "beto", "assistant", "No está en el manual.", "2026-12-01T10:02:05Z"), politica: "no_tengo_soporte" },
    ]);
    expect(filtrarConsultas(lista, { senal: "pulgar" }).map((c) => c.alumno)).toEqual(["ana"]);
    expect(filtrarConsultas(lista, { senal: "respaldo" }).map((c) => c.alumno)).toEqual(["beto"]);
    const repetidas = Array.from({ length: 5 }, (_, i) => ({
      sesionId: `s${i}`,
      alumno: `a${i}`,
      texto: i < 4 ? `¿Cuándo lleva tilde la palabra más ${i}?` : "¿Qué es un adverbio de lugar?",
      creado: "2026-12-01T10:00:00Z",
      sinSoporte: false,
      tema: temaDeTexto(i < 4 ? "tilde" : "adverbio")!,
    }));
    const ejemplos = ejemplosPorTema(repetidas, 3);
    expect(ejemplos.every((grupo) => grupo.ejemplos.length <= 3)).toBe(true);
    expect(ejemplos.find((grupo) => grupo.tema.id === "acentuacion")?.ejemplos.length).toBeLessThanOrEqual(3);
  });
});
