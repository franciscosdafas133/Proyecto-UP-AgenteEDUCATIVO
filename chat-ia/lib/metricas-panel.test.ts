import { describe, expect, it } from "vitest";
import {
  agregarResultadosQuiz,
  alumnosRecientes,
  anuncioLectura,
  esOmitidoQuiz,
  mensajeModulo,
  notaDemo,
  resumirFotos,
} from "./metricas-panel";

describe("estado de cada módulo", () => {
  const vacio = "Aún no hay quizzes entregados.";

  it("un fallo de lectura no se presenta como tarjeta vacía", () => {
    const fallo = mensajeModulo("los quizzes prácticos", true, 0, vacio);
    expect(fallo.tipo).toBe("error");
    expect(fallo.texto).not.toBe(vacio);
    expect(fallo.texto).toMatch(/falló la lectura/);
    expect(mensajeModulo("los quizzes prácticos", false, 0, vacio)).toEqual({ tipo: "vacio", texto: vacio });
  });

  it("anuncia cuando la lectura llegó al tope", () => {
    expect(anuncioLectura("Preguntas", 1000, false, 120)).toMatch(/tope/);
    expect(anuncioLectura("Preguntas", 3, true, 120)).toMatch(/completa/);
  });

  it("un fallo a mitad de página no se anuncia como tope", () => {
    const texto = anuncioLectura("Preguntas", 1000, false, 120, true);
    expect(texto).toMatch(/fallo parcial/);
    expect(texto).not.toMatch(/tope/);
  });

  it("el rótulo de demo coincide con lo que la lectura pudo aplicar", () => {
    expect(notaDemo(true, false, 120, "Quizzes")).toMatch(/sin cuentas de prueba/);
    expect(notaDemo(true, false, 120, "Quizzes")).not.toMatch(/con cuentas demo/);
    expect(notaDemo(true, true, 120, "Quizzes")).toMatch(/con cuentas demo/);
    expect(notaDemo(false, true, 7, "Fotos")).toMatch(/sin cuentas demo/);
  });
});

describe("quiz: omitidos y descuentos", () => {
  it("un ítem en blanco no entra en con descuento", () => {
    const filas = agregarResultadosQuiz([
      { tema: "coma", formato: "texto", tipoError: "Puntuación", puntos: 0, maximo: 1, respuesta: { respuesta: "" } },
      { tema: "coma", formato: "texto", tipoError: "Puntuación", puntos: 0, maximo: 1, respuesta: { respuesta: "mal" } },
      { tema: "coma", formato: "texto", tipoError: "Puntuación", puntos: 1, maximo: 1, respuesta: { respuesta: "bien" } },
    ]);
    expect(filas).toHaveLength(1);
    expect(filas[0]).toMatchObject({ presentados: 3, respondidos: 2, omitidos: 1, conDescuento: 1 });
    expect(esOmitidoQuiz({ explicacion: "La respuesta está en blanco.", respuesta: null })).toBe(true);
    expect(esOmitidoQuiz({ explicacion: "Falta la coma.", respuesta: { respuesta: "texto" } })).toBe(false);
  });

  it("un quiz terminado con respuestas vacías no descuenta el ítem sin clave", () => {
    // quiz_practico_docente, case omitido (20261206300000_panel_metricas.sql):
    // when jsonb_typeof(q.estado->'respuestas'->(r->>'id')) is null then true
    // when jsonb_typeof(...) = 'object' then todos los campos en blanco
    // else coalesce(r->>'explicacion', '') = 'La respuesta está en blanco.'
    const filas = agregarResultadosQuiz([
      { tema: "coma", formato: "puntuacion", tipoError: "Puntuación", puntos: 0, maximo: 1, explicacion: "Falta la coma del vocativo." },
    ]);
    expect(filas).toHaveLength(1);
    expect(filas[0]).toMatchObject({ presentados: 1, respondidos: 0, omitidos: 1, conDescuento: 0, puntos: 0, maximo: 1 });
    expect(esOmitidoQuiz({ explicacion: "Falta la coma del vocativo." })).toBe(true);
    expect(esOmitidoQuiz({ explicacion: "La respuesta está en blanco.", respuesta: null })).toBe(true);
    expect(esOmitidoQuiz({ explicacion: "Falta la coma del vocativo.", respuesta: null })).toBe(false);
    expect(esOmitidoQuiz({ explicacion: "La respuesta está en blanco.", respuesta: { respuesta: "texto" } })).toBe(false);
  });
});

describe("fotos", () => {
  it("separa el fallo de lectura del pendiente de confirmación", () => {
    const resumen = resumirFotos([
      { estado: "pendiente", total: 2 },
      { estado: "fallo_lectura", total: 3 },
      { estado: "primera", total: 1 },
    ]);
    expect(resumen.pendienteConfirmacion).toBe(2);
    expect(resumen.falloLectura).toBe(3);
    expect(resumen.subidas).toBe(3);
  });
});

describe("activos de la práctica paso a paso", () => {
  it("solo suma alumnos con un evento dentro de la ventana", () => {
    const ahora = new Date("2026-12-03T15:00:00Z").getTime();
    const nombres = alumnosRecientes([
      { alumno: "ana", de_demo: false, creado: "2026-12-02T15:00:00Z" },
      { alumno: "beto", de_demo: false, creado: "2026-10-01T15:00:00Z" },
      { alumno: "demo", de_demo: true, creado: "2026-12-02T15:00:00Z" },
    ], false, ahora);
    expect(nombres).toEqual(["ana"]);
  });
});
