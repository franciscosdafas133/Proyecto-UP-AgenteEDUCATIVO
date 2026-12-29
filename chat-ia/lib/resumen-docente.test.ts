import { describe, expect, it } from "vitest";
import type { FilaAlumno, FilaTema, Panel } from "./panel";
import {
  alumnosApoyo,
  claveSemana,
  erroresParaClase,
  focoDeClase,
  periodoDe,
  saludo,
  temasDificiles,
  textoParaCopiar,
  tonoAcierto,
} from "./resumen-docente";
import { SIN_TEMA, temaPorId } from "./temas";

const acentuacion = temaPorId("acentuacion")!;
const coma = temaPorId("coma")!;
const verbo = temaPorId("verbo")!;

function tema(t: FilaTema["tema"], p: Partial<FilaTema> = {}): FilaTema {
  const respuestas = p.respuestas ?? 0;
  const aciertos = p.aciertos ?? 0;
  return {
    tema: t, preguntas: 0, alumnos: 0, respuestas, aciertos,
    tasa: respuestas > 0 ? aciertos / respuestas : null, fallos: [], pedidos: [], ...p,
  };
}

function alumno(p: Partial<FilaAlumno>): FilaAlumno {
  return { alumno: "x@alum.up.edu.pe", sesionReciente: "s", preguntas: 0, respuestas: 0, aciertos: 0, tasa: null, temasDificiles: [], ultimo: "", ...p };
}

function panel(p: Partial<Panel>): Panel {
  return {
    resumen: { alumnos: 0, alumnosSemana: 0, conversaciones: 0, preguntas: 0, preguntasSemana: 0, respuestas: 0, aciertos: 0, tasa: null, sinSoporte: 0, ventanaDias: 7, notaActivos: "" },
    historico: { practicas: 0, respuestas: 0, aciertos: 0, alumnos: 0 },
    incompatibles: 0, tendenciaPeriodo: "", temas: [], frecuentes: [], vacios: [], semanas: [], tendencia: [], franjas: [],
    alumnos: [], ayuda: { respuestas: 0, porPolitica: [], pistas: 0, soluciones: 0, resueltoSolo: 0, resueltoPluma: 0, alumnosSolucion: [] },
    valoraciones: { utiles: 0, noUtiles: 0, porTema: [], malas: [] },
    erroresIA: { grupos: [], pendientes: [], revisados: 0, confirmados: 0, etiquetados: 0, descartes: [] },
    acciones: [], ...p,
  };
}

describe("periodoDe", () => {
  it("usa 7 días si el valor no es conocido", () => {
    expect(periodoDe(undefined).dias).toBe(7);
    expect(periodoDe("otro").dias).toBe(7);
    expect(periodoDe("semestre").dias).toBe(120);
  });
});

describe("tonoAcierto", () => {
  it("separa en rojo, ámbar y verde", () => {
    expect(tonoAcierto(null)).toBe("sin");
    expect(tonoAcierto(0.49)).toBe("bajo");
    expect(tonoAcierto(0.5)).toBe("medio");
    expect(tonoAcierto(0.7)).toBe("alto");
  });
});

describe("focoDeClase", () => {
  it("elige el tema de menor acierto con suficientes respuestas", () => {
    const datos = panel({
      resumen: { ...panel({}).resumen, preguntas: 12 },
      temas: [
        tema(verbo, { preguntas: 6 }),
        tema(acentuacion, { preguntas: 4, respuestas: 4, aciertos: 1 }),
        tema(coma, { preguntas: 2, respuestas: 2, aciertos: 0 }),
      ],
    });
    const foco = focoDeClase(datos)!;
    expect(foco.tema.id).toBe("acentuacion");
    expect(foco.titulo).toBe("Repasa Acentuación en la próxima clase");
    expect(foco.detalle).toBe("Acentuación reúne el 33 % de las preguntas y en las prácticas se acierta el 25 % (1 de 4). Manual, pp. 8–15.");
  });

  it("sin prácticas suficientes, usa el tema más preguntado y nunca el sin tema", () => {
    const datos = panel({
      resumen: { ...panel({}).resumen, preguntas: 9 },
      temas: [tema(SIN_TEMA, { preguntas: 5 }), tema(verbo, { preguntas: 4 })],
    });
    expect(focoDeClase(datos)?.tema.id).toBe("verbo");
    expect(focoDeClase(panel({}))).toBeNull();
  });
});

describe("temasDificiles", () => {
  it("pone primero los temas con práctica y bajo acierto, y mide la barra por preguntas", () => {
    const lista = temasDificiles([
      tema(verbo, { preguntas: 8 }),
      tema(acentuacion, { preguntas: 4, respuestas: 4, aciertos: 0 }),
      tema(coma, { preguntas: 2, respuestas: 4, aciertos: 3 }),
      tema(SIN_TEMA, { preguntas: 20 }),
    ]);
    expect(lista.map((fila) => fila.tema.id)).toEqual(["acentuacion", "coma", "verbo"]);
    expect(lista.map((fila) => fila.tono)).toEqual(["bajo", "alto", "sin"]);
    expect(lista[2].ancho).toBe(100);
    expect(lista[0].ancho).toBe(50);
  });
});

describe("alumnosApoyo", () => {
  it("marca bajo acierto y ayuda sin intentar, sin repetir al alumno", () => {
    const datos = panel({
      alumnos: [
        alumno({ alumno: "a@x", respuestas: 4, aciertos: 1, tasa: 0.25, temasDificiles: [acentuacion] }),
        alumno({ alumno: "b@x", respuestas: 2, aciertos: 0, tasa: 0 }),
        alumno({ alumno: "c@x", respuestas: 4, aciertos: 4, tasa: 1 }),
      ],
      ayuda: { ...panel({}).ayuda, alumnosSolucion: [
        { alumno: "d@x", soluciones: 3, pistas: 1, sesionId: "s" },
        { alumno: "e@x", soluciones: 1, pistas: 0, sesionId: "s" },
      ] },
    });
    const practica = { alumnosAyuda: [{ alumno: "a@x", sinIntento: 2, ultimoRecurso: 0 }, { alumno: "f@x", sinIntento: 1, ultimoRecurso: 1 }] };
    const lista = alumnosApoyo(datos, practica as never);
    expect(lista).toEqual([
      { alumno: "a@x", motivo: "apoyo", detalle: "25 % en Acentuación" },
      { alumno: "f@x", motivo: "pistas", detalle: "pidió ayuda sin intentar 1 vez" },
      { alumno: "d@x", motivo: "pistas", detalle: "pidió la solución sin intentar" },
    ]);
  });
});

describe("erroresParaClase", () => {
  it("agrupa por enunciado y ordena por veces", () => {
    const fallo = (alumnoId: string, enunciado: string) => ({ sesionId: "s", alumno: alumnoId, enunciado, elegida: "b) x", correcta: "a) y", porQue: "Porque sí." });
    const lista = erroresParaClase([
      tema(acentuacion, { fallos: [fallo("a", "¿Hiato?"), fallo("b", "¿Hiato?"), fallo("a", "¿Aguda?")] }),
      tema(SIN_TEMA, { fallos: [fallo("c", "Otra"), fallo("d", "Otra"), fallo("e", "Otra")] }),
    ]);
    expect(lista.map((fila) => [fila.enunciado, fila.veces, fila.alumnos])).toEqual([["¿Hiato?", 2, 2], ["¿Aguda?", 1, 1]]);
    expect(textoParaCopiar(lista[0])).toBe("¿Hiato?\n\nRespuesta correcta: a) y\nPorque sí.\n\nManual: Acentuación, pp. 8–15.");
    expect(textoParaCopiar({ ...lista[0], porQue: "Lleva tilde (p. 14)." })).toBe(
      "¿Hiato?\n\nRespuesta correcta: a) y\nLleva tilde (p. 10).\n\nManual: Acentuación, pp. 8–15.",
    );
  });
});

describe("claveSemana y saludo", () => {
  it("usan la hora de Lima", () => {
    // Lunes 7 de diciembre de 2026, 03:00 UTC = domingo 6, 22:00 en Lima.
    expect(claveSemana(new Date("2026-12-07T03:00:00Z"))).toBe("2026-S49");
    expect(claveSemana(new Date("2026-12-07T06:00:00Z"))).toBe("2026-S50");
    expect(saludo(new Date("2026-12-09T14:00:00Z"))).toBe("Buenos días");
    expect(saludo(new Date("2026-12-09T20:00:00Z"))).toBe("Buenas tardes");
    expect(saludo(new Date("2026-12-10T02:00:00Z"))).toBe("Buenas noches");
  });
});
