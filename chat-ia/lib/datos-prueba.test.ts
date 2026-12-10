import { describe, expect, it } from "vitest";
import { casosDeBanco, elegirAlumnos, generarDatos, type AlumnoPrueba, type BancoPrueba, type Lote } from "./datos-prueba";
import { armarPanel, type FilaPrueba, type FilaTurno } from "./panel";
import { armarPractica, type FilaEvento } from "./practica-panel";
import { alumnosApoyo, erroresParaClase, focoDeClase, temasDificiles } from "./resumen-docente";

function alumnos(): AlumnoPrueba[] {
  return ["a", "b", "c"].flatMap((seccion) =>
    Array.from({ length: 30 }, (_, i) => {
      const correo = `pluma.${seccion}${String(i + 1).padStart(2, "0")}@alum.up.edu.pe`;
      return { userId: `u-${correo}`, correo, seccion: seccion.toUpperCase() };
    }),
  );
}

function caso(tema: string, n: number) {
  return {
    principal: {
      pregunta: `Pregunta ${n} de ${tema}`, reformulacion: `¿Duda ${n} sobre ${tema}?`, idea: `Idea ${n} de ${tema}.`,
      opciones: ["Correcta", "Otra", "Tercera"], correcta: 0, pagina: tema === "acentuacion" ? 12 : 80, pista: "Pista",
      errores: [{ texto: "Confusión típica." }],
    },
  };
}

function bancos(): BancoPrueba[] {
  return ["acentuacion", "coma", "verbo"].map((tema) => ({
    id: `banco-${tema}`, tema, casos: casosDeBanco({ casos: [caso(tema, 1), caso(tema, 2), caso(tema, 3)] }),
  }));
}

let contador = 0;
const uuid = () => `00000000-0000-4000-8000-${String(++contador).padStart(12, "0")}`;
const ahora = new Date("2026-12-09T20:00:00Z");

function aFilas(lote: Lote, elegidos: AlumnoPrueba[]) {
  const correo = new Map(elegidos.map((a) => [a.userId, a.correo]));
  const sesionDe = new Map(lote.sesiones.map((s) => [s.id as string, correo.get(s.user_id as string)!]));
  const etiqueta = new Map(lote.etiquetas.map((e) => [e.turno_id as string, e]));
  const turnos: FilaTurno[] = lote.turnos.map((t) => {
    const e = etiqueta.get(t.id as string);
    return {
      turno_id: t.id as string, sesion_id: t.sesion_id as string, alumno: sesionDe.get(t.sesion_id as string)!, de_demo: true,
      rol: t.rol as string, texto: t.texto_anonimizado as string, paginas: t.paginas_recuperadas, creado: t.creado as string,
      politica: t.politica as string | null, valoracion: t.valoracion as number | null,
      tipo_error: (e?.tipo_error as string | null) ?? null, detalle: (e?.detalle as string | null) ?? null,
      resuelto: (e?.resuelto as boolean | null) ?? null, validado: (e?.validado as boolean | null) ?? null,
    };
  });
  const pruebas: FilaPrueba[] = lote.pruebas.map((p) => ({
    sesion_id: p.sesion_id as string, alumno: sesionDe.get(p.sesion_id as string)!, de_demo: true, estado: p.estado, actualizado: p.actualizado as string,
  }));
  const practica = new Map(lote.practicas.map((p) => [p.id as string, p]));
  const eventos: FilaEvento[] = lote.eventos.map((e) => {
    const p = practica.get(e.practica_id as string)!;
    return {
      practica_id: e.practica_id as string, alumno: correo.get(p.user_id as string)!, de_demo: true, tema: p.tema as string,
      terminado: p.terminado as boolean, creado: e.creado as string, fase: e.fase as string, caso: e.caso as number,
      accion: e.accion as string, rama: e.rama as string | null, nivel: e.nivel as number, resultado: e.resultado as string | null,
      revelo: false, clasificador: e.clasificador as string | null, texto: null, ms: e.ms as number,
    };
  });
  return { turnos, pruebas, eventos };
}

describe("casosDeBanco", () => {
  it("descarta casos sin pregunta, opciones o página", () => {
    const casos = casosDeBanco({ casos: [caso("coma", 1), { principal: { pregunta: "Sin opciones", idea: "x", pagina: 80 } }, {}] });
    expect(casos).toHaveLength(1);
    expect(casos[0]).toMatchObject({ pregunta: "Pregunta 1 de coma", correcta: 0, pagina: 80, error: "Confusión típica." });
    expect(casosDeBanco(null)).toEqual([]);
  });
});

describe("elegirAlumnos", () => {
  it("toma 15 por sección y nunca pluma.a01 ni pluma.a08", () => {
    const elegidos = elegirAlumnos(alumnos());
    expect(elegidos).toHaveLength(45);
    for (const seccion of ["A", "B", "C"]) expect(elegidos.filter((a) => a.seccion === seccion)).toHaveLength(15);
    const correos = elegidos.map((a) => a.correo);
    expect(correos).not.toContain("pluma.a01@alum.up.edu.pe");
    expect(correos).not.toContain("pluma.a08@alum.up.edu.pe");
    expect(correos).toContain("pluma.b08@alum.up.edu.pe");
  });
});

describe("generarDatos", () => {
  const elegidos = elegirAlumnos(alumnos());
  const lote = generarDatos({
    alumnos: elegidos, bancos: bancos(), cursoId: "curso", ahora, uuid,
    conAlias: new Set(["pluma.a02@alum.up.edu.pe"]), codigosUsados: new Set(["000200000"]),
  });

  it("solo usa a los alumnos elegidos y fechas que no pasan de ahora", () => {
    const ids = new Set(elegidos.map((a) => a.userId));
    for (const fila of [...lote.sesiones, ...lote.practicas, ...lote.quizzes, ...lote.fotos]) expect(ids.has(fila.user_id as string)).toBe(true);
    for (const fila of [...lote.turnos]) expect(new Date(fila.creado as string).getTime()).toBeLessThanOrEqual(ahora.getTime());
    expect(lote.fotos.every((f) => ahora.getTime() - new Date(f.creado as string).getTime() <= 8 * 86400000)).toBe(true);
  });

  it("vincula cada respuesta con su pregunta y etiqueta solo turnos del alumno", () => {
    const usuario = new Set(lote.turnos.filter((t) => t.rol === "user").map((t) => t.id));
    for (const t of lote.turnos.filter((t) => t.rol === "assistant")) expect(usuario.has(t.pregunta_id)).toBe(true);
    for (const e of lote.etiquetas) expect(usuario.has(e.turno_id)).toBe(true);
  });

  it("pone nombre solo a quien no lo tiene, con códigos únicos y válidos", () => {
    expect(lote.alias).toHaveLength(44);
    expect(lote.alias.some((a) => a.correo === "pluma.a02@alum.up.edu.pe")).toBe(false);
    const codigos = lote.alias.map((a) => a.codigo);
    expect(new Set(codigos).size).toBe(codigos.length);
    expect(codigos.every((c) => /^000\d{6}$/.test(c) && c !== "000200000")).toBe(true);
  });

  it("deja la sala del docente llena en los 7 días", () => {
    const { turnos, pruebas, eventos } = aFilas(lote, elegidos);
    const datos = armarPanel(turnos, pruebas, { incluirDemo: true, ahora, ventanaDias: 7 });
    const practica = armarPractica(eventos, { incluirDemo: true });
    expect(datos.resumen.alumnosSemana).toBeGreaterThan(20);
    expect(datos.resumen.preguntas).toBeGreaterThan(30);
    expect(datos.resumen.sinSoporte).toBeGreaterThan(0);
    expect(datos.resumen.tasa).not.toBeNull();
    expect(focoDeClase(datos)?.tema.id).toBe("acentuacion");
    expect(temasDificiles(datos.temas)[0].tono).toBe("bajo");
    expect(erroresParaClase(datos.temas).length).toBeGreaterThan(0);
    expect(alumnosApoyo(datos, practica).some((a) => a.motivo === "pistas")).toBe(true);
    expect(datos.frecuentes.some((g) => g.alumnos > 1)).toBe(true);
    expect(datos.erroresIA.grupos.length).toBeGreaterThan(0);
    expect(practica.practicas).toBeGreaterThan(0);
  });

  it("con la misma semilla da los mismos datos", () => {
    let n = 0;
    const fijo = () => `id-${++n}`;
    const uno = generarDatos({ alumnos: elegidos.slice(0, 5), bancos: bancos(), cursoId: "c", ahora, uuid: fijo });
    n = 0;
    const dos = generarDatos({ alumnos: elegidos.slice(0, 5), bancos: bancos(), cursoId: "c", ahora, uuid: fijo });
    expect(dos).toEqual(uno);
  });
});
