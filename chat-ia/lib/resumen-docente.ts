// Portada de la sala del docente: qué llevar a la próxima clase y a quién mirar.
// Funciones puras sobre lo que ya calcula armarPanel; la vista solo las pinta.

import { paginasImpresasEnTexto } from "./pagina-impresa";
import type { Fallo, FilaAlumno, FilaTema, Panel } from "./panel";
import type { PanelPractica } from "./practica-panel";
import { paginasDeTema, SIN_TEMA, type Tema } from "./temas";

const MIN_RESPUESTAS = 3;
const LIMA = -5 * 60 * 60 * 1000;

export const PERIODOS = [
  { id: "7", nombre: "7 días", dias: 7 },
  { id: "30", nombre: "30 días", dias: 30 },
  { id: "semestre", nombre: "Semestre", dias: 120 },
] as const;

export type Periodo = (typeof PERIODOS)[number];

export function periodoDe(valor: string | undefined): Periodo {
  return PERIODOS.find((periodo) => periodo.id === valor) ?? PERIODOS[0];
}

function pct(valor: number): string {
  return `${Math.round(valor * 100)} %`;
}

// Rojo bajo 50 %, ámbar entre 50 % y 70 %, verde desde 70 %. Sin prácticas: neutro.
export type Tono = "bajo" | "medio" | "alto" | "sin";

export function tonoAcierto(tasa: number | null): Tono {
  if (tasa === null) return "sin";
  if (tasa < 0.5) return "bajo";
  if (tasa < 0.7) return "medio";
  return "alto";
}

export type Foco = {
  tema: Tema;
  titulo: string;
  detalle: string;
};

function delManual(temas: FilaTema[]): FilaTema[] {
  return temas.filter((fila) => fila.tema.id !== SIN_TEMA.id);
}

// El tema con menos acierto en las prácticas; si nadie practicó lo suficiente, el más preguntado.
export function focoDeClase(datos: Panel): Foco | null {
  const temas = delManual(datos.temas);
  const dificil = temas
    .filter((fila) => fila.tasa !== null && fila.respuestas >= MIN_RESPUESTAS && fila.tasa < 0.7)
    .sort((a, b) => (a.tasa ?? 1) - (b.tasa ?? 1) || b.preguntas - a.preguntas)[0];
  const consultado = [...temas].filter((fila) => fila.preguntas > 0).sort((a, b) => b.preguntas - a.preguntas)[0];
  const fila = dificil ?? consultado;
  if (!fila) return null;
  const partes: string[] = [];
  if (fila.preguntas > 0 && datos.resumen.preguntas > 0) {
    partes.push(`${fila.tema.nombre} reúne el ${pct(fila.preguntas / datos.resumen.preguntas)} de las preguntas`);
  }
  if (fila.tasa !== null) {
    partes.push(`en las prácticas se acierta el ${pct(fila.tasa)} (${fila.aciertos} de ${fila.respuestas})`);
  }
  const detalle = partes.length > 0
    ? `${partes.join(" y ")}. Manual, ${paginasDeTema(fila.tema)}.`
    : `Manual, ${paginasDeTema(fila.tema)}.`;
  return {
    tema: fila.tema,
    titulo: `Repasa ${fila.tema.nombre} en la próxima clase`,
    detalle: detalle.charAt(0).toUpperCase() + detalle.slice(1),
  };
}

export type TemaDificil = {
  tema: Tema;
  preguntas: number;
  respuestas: number;
  tasa: number | null;
  tono: Tono;
  // Largo de la barra, de 0 a 100: la cantidad de preguntas frente al tema más preguntado.
  ancho: number;
};

// Primero los temas con práctica, de menor a mayor acierto; luego los más preguntados.
export function temasDificiles(temas: FilaTema[], cantidad = 4): TemaDificil[] {
  const lista = delManual(temas).filter((fila) => fila.preguntas > 0 || fila.respuestas > 0);
  const maximo = Math.max(1, ...lista.map((fila) => fila.preguntas));
  return [...lista]
    .sort((a, b) => {
      const conA = a.tasa !== null ? 0 : 1;
      const conB = b.tasa !== null ? 0 : 1;
      return conA - conB || (a.tasa ?? 0) - (b.tasa ?? 0) || b.preguntas - a.preguntas;
    })
    .slice(0, cantidad)
    .map((fila) => ({
      tema: fila.tema,
      preguntas: fila.preguntas,
      respuestas: fila.respuestas,
      tasa: fila.tasa,
      tono: tonoAcierto(fila.tasa),
      ancho: fila.preguntas > 0 ? Math.max(4, Math.round((fila.preguntas / maximo) * 100)) : 0,
    }));
}

export type Apoyo = {
  alumno: string;
  motivo: "apoyo" | "pistas";
  detalle: string;
};

function detalleBajo(fila: FilaAlumno): string {
  const tema = fila.temasDificiles[0];
  return tema ? `${pct(fila.tasa ?? 0)} en ${tema.nombre}` : `${pct(fila.tasa ?? 0)} de acierto en prácticas`;
}

// Quienes aciertan menos de la mitad y quienes piden la solución o el material sin intentar.
export function alumnosApoyo(datos: Panel, practica: PanelPractica | null): Apoyo[] {
  const salida = new Map<string, Apoyo>();
  const bajos = datos.alumnos
    .filter((fila) => fila.tasa !== null && fila.respuestas >= MIN_RESPUESTAS && fila.tasa < 0.5)
    .sort((a, b) => (a.tasa ?? 0) - (b.tasa ?? 0));
  for (const fila of bajos) salida.set(fila.alumno, { alumno: fila.alumno, motivo: "apoyo", detalle: detalleBajo(fila) });
  for (const fila of practica?.alumnosAyuda ?? []) {
    if (salida.has(fila.alumno) || fila.sinIntento === 0) continue;
    salida.set(fila.alumno, {
      alumno: fila.alumno,
      motivo: "pistas",
      detalle: `pidió ayuda sin intentar ${fila.sinIntento} ${fila.sinIntento === 1 ? "vez" : "veces"}`,
    });
  }
  for (const fila of datos.ayuda.alumnosSolucion) {
    if (salida.has(fila.alumno) || fila.soluciones < 2 || fila.soluciones <= fila.pistas) continue;
    salida.set(fila.alumno, { alumno: fila.alumno, motivo: "pistas", detalle: "pidió la solución sin intentar" });
  }
  return [...salida.values()];
}

export type ErrorClase = {
  tema: Tema;
  enunciado: string;
  correcta: string;
  porQue: string;
  veces: number;
  alumnos: number;
};

// Las preguntas de práctica que más se fallaron, una por enunciado.
export function erroresParaClase(temas: FilaTema[], cantidad = 8): ErrorClase[] {
  const grupos = new Map<string, { tema: Tema; fallo: Fallo; veces: number; alumnos: Set<string> }>();
  for (const fila of delManual(temas)) {
    for (const fallo of fila.fallos) {
      if (!fallo.enunciado.trim()) continue;
      const clave = `${fila.tema.id}\u0000${fallo.enunciado}`;
      const grupo = grupos.get(clave) ?? { tema: fila.tema, fallo, veces: 0, alumnos: new Set<string>() };
      grupo.veces += 1;
      grupo.alumnos.add(fallo.alumno);
      grupos.set(clave, grupo);
    }
  }
  return [...grupos.values()]
    .sort((a, b) => b.veces - a.veces || b.alumnos.size - a.alumnos.size)
    .slice(0, cantidad)
    .map(({ tema, fallo, veces, alumnos }) => ({
      tema,
      enunciado: fallo.enunciado,
      correcta: fallo.correcta,
      porQue: fallo.porQue,
      veces,
      alumnos: alumnos.size,
    }));
}

export function textoParaCopiar(error: ErrorClase): string {
  const partes = [error.enunciado, "", `Respuesta correcta: ${error.correcta}`];
  if (error.porQue) partes.push(paginasImpresasEnTexto(error.porQue));
  partes.push("", `Manual: ${error.tema.nombre}, ${paginasDeTema(error.tema)}.`);
  return partes.join("\n");
}

// Semana ISO en hora de Lima: el aviso semanal se muestra una vez por cada clave.
export function claveSemana(fecha: Date): string {
  const lima = new Date(fecha.getTime() + LIMA);
  const dia = (lima.getUTCDay() + 6) % 7;
  const jueves = new Date(Date.UTC(lima.getUTCFullYear(), lima.getUTCMonth(), lima.getUTCDate() - dia + 3));
  const inicioAnio = new Date(Date.UTC(jueves.getUTCFullYear(), 0, 1));
  const semana = Math.ceil(((jueves.getTime() - inicioAnio.getTime()) / 86400000 + 1) / 7);
  return `${jueves.getUTCFullYear()}-S${String(semana).padStart(2, "0")}`;
}

export function saludo(fecha: Date): string {
  const hora = new Date(fecha.getTime() + LIMA).getUTCHours();
  if (hora >= 5 && hora < 12) return "Buenos días";
  if (hora >= 12 && hora < 19) return "Buenas tardes";
  return "Buenas noches";
}
