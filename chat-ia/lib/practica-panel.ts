import { temaPorId } from "@/lib/temas";

// Métricas de la práctica paso a paso para el docente (fila = un evento de practicas_docente).

export type FilaEvento = {
  practica_id: string;
  alumno: string;
  de_demo: boolean;
  tema: string;
  terminado: boolean;
  creado: string;
  fase: string;
  caso: number;
  accion: string;
  rama: string | null;
  nivel: number;
  resultado: string | null;
  revelo: boolean;
  clasificador: string | null;
  texto: string | null;
  ms: number | null;
};

export type TemaPractica = {
  id: string;
  nombre: string;
  practicas: number;
  terminadas: number;
  alumnos: number;
  comprobadas: number;
  // TASK-67: el caso parecido es opcional; «resueltas» cuenta lo resuelto sin ver la respuesta (construida + comprobada).
  resueltas: number;
  conMaterial: number;
  paraRepasar: number;
  // Promedio del nivel de ayuda más alto que se usó en cada pregunta resuelta (0-4).
  nivelMedio: number | null;
  // Pidió ver el material (niveles 3-4) sin haber escrito un intento.
  ayudaSinIntento: number;
  ultimoRecurso: number;
  errores: number;
};

export type PanelPractica = {
  practicas: number;
  terminadas: number;
  alumnos: number;
  respuestas: number;
  revelaciones: number;
  porClasificador: Record<string, number>;
  temas: TemaPractica[];
  alumnosAyuda: { alumno: string; sinIntento: number; ultimoRecurso: number }[];
};

export function armarPractica(filas: FilaEvento[], { incluirDemo = false } = {}): PanelPractica {
  const visibles = filas.filter((f) => incluirDemo || !f.de_demo);
  const practicas = new Map<string, { tema: string; alumno: string; terminado: boolean }>();
  const porTema = new Map<string, TemaPractica & { _alumnos: Set<string>; _niveles: number[] }>();
  const porAlumno = new Map<string, { sinIntento: number; ultimoRecurso: number }>();
  const porClasificador: Record<string, number> = {};
  let respuestas = 0;
  let revelaciones = 0;
  // Nivel máximo usado en la pregunta en curso de cada práctica.
  const nivelEnCurso = new Map<string, number>();

  for (const f of visibles) {
    practicas.set(f.practica_id, { tema: f.tema, alumno: f.alumno, terminado: f.terminado });
    let t = porTema.get(f.tema);
    if (!t) {
      t = {
        id: f.tema,
        nombre: temaPorId(f.tema)?.nombre ?? f.tema,
        practicas: 0, terminadas: 0, alumnos: 0, comprobadas: 0, resueltas: 0, conMaterial: 0, paraRepasar: 0,
        nivelMedio: null, ayudaSinIntento: 0, ultimoRecurso: 0, errores: 0,
        _alumnos: new Set(), _niveles: [],
      };
      porTema.set(f.tema, t);
    }
    t._alumnos.add(f.alumno);
    const alumno = porAlumno.get(f.alumno) ?? { sinIntento: 0, ultimoRecurso: 0 };
    porAlumno.set(f.alumno, alumno);

    if (f.revelo) revelaciones += 1;
    if (f.accion === "responder") {
      respuestas += 1;
      if (f.clasificador) porClasificador[f.clasificador] = (porClasificador[f.clasificador] ?? 0) + 1;
    }
    nivelEnCurso.set(f.practica_id, Math.max(nivelEnCurso.get(f.practica_id) ?? 0, f.nivel));
    if (f.rama === "error") t.errores += 1;
    if (f.rama === "ayuda_bloqueada") {
      t.ayudaSinIntento += 1;
      alumno.sinIntento += 1;
    }
    if (f.rama === "ultimo_recurso") {
      t.ultimoRecurso += 1;
      alumno.ultimoRecurso += 1;
    }
    if (f.resultado) {
      if (f.resultado === "comprobada") t.comprobadas += 1;
      if (f.resultado === "construida" || f.resultado === "comprobada") t.resueltas += 1;
      if (f.resultado === "con_material") t.conMaterial += 1;
      if (f.resultado === "para_repasar") t.paraRepasar += 1;
      if (f.fase !== "cierre") t._niveles.push(nivelEnCurso.get(f.practica_id) ?? 0);
      nivelEnCurso.set(f.practica_id, 0);
    }
  }

  for (const [, p] of practicas) {
    const t = porTema.get(p.tema)!;
    t.practicas += 1;
    if (p.terminado) t.terminadas += 1;
  }
  const temas = [...porTema.values()]
    .map(({ _alumnos, _niveles, ...t }) => ({
      ...t,
      alumnos: _alumnos.size,
      nivelMedio: _niveles.length ? _niveles.reduce((a, b) => a + b, 0) / _niveles.length : null,
    }))
    .sort((a, b) => b.practicas - a.practicas);

  return {
    practicas: practicas.size,
    terminadas: [...practicas.values()].filter((p) => p.terminado).length,
    alumnos: new Set([...practicas.values()].map((p) => p.alumno)).size,
    respuestas,
    revelaciones,
    porClasificador,
    temas,
    alumnosAyuda: [...porAlumno.entries()]
      .map(([alumno, v]) => ({ alumno, ...v }))
      .filter((a) => a.sinIntento + a.ultimoRecurso > 0)
      .sort((a, b) => b.sinIntento + b.ultimoRecurso - (a.sinIntento + a.ultimoRecurso)),
  };
}
