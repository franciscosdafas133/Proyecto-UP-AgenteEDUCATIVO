// Centro de control del equipo: tipos y cálculos. Funciones puras sobre lo que devuelve la base, donde cada alumno es
// un número. El nombre se pone al pintar, y solo si no están ocultos.
import calendario from "./calendario-2027-0.json";
import { hoy } from "./calendario";
import { consultas, type Consulta } from "./panel";
import type { Database, Json } from "./supabase/database.types";

type Funciones = Database["public"]["Functions"];
export type TurnoEquipo = Funciones["centro_turnos"]["Returns"][number];
export type Marcada = Funciones["centro_marcadas"]["Returns"][number];
export type FilaEjercicio = Funciones["equipo_practica"]["Returns"][number];
export type FilaPregunta = Funciones["equipo_quiz"]["Returns"][number];
export type FilaEncuesta = Funciones["centro_encuesta"]["Returns"][number];
export type FilaAlumno = Funciones["centro_alumnos"]["Returns"][number];
export type Marca = { causa: string; nota: string; resuelta: boolean };

export type Inicio = {
  pulgar: number; revisar: number; respaldo: number; marcas: number;
  ultimos: { turno_id: string; sesion_id: string; alumno: number; ensayo: boolean; texto: string | null; creado: string }[];
};

export type DetalleAlumno = {
  alumno: number; ensayo: boolean; nombre: string | null; codigo: string | null; correo: string | null;
  conversaciones: { sesion_id: string; ultimo: string; mensajes: number; primera: string | null; ultimo_turno: string }[];
  practicas: {
    id: string; tema: string; terminado: boolean; actualizado: string;
    eventos: { id: number; fase: string; caso: number; accion: string; nivel: number; resultado: string | null; texto: string | null }[];
  }[];
  quizzes: {
    id: string; titulo: string; terminado: boolean; actualizado: string;
    preguntas: {
      id: string; enunciado: string | null; texto: string | null; respuesta: Record<string, string> | null;
      puntos: number | null; maximo: number | null; pendiente: boolean | null;
    }[];
  }[];
  errores: { turno_id: string; sesion_id: string; creado: string; tipo_error: string; detalle: string | null; validado: boolean | null; texto: string | null }[];
  pruebas: { momento: string; empezado: string; entregado: string | null; encuesta_entregada: string | null; preguntas: Json; encuesta: Json }[];
  uso: Uso[];
};
type Uso = { dia: string; mensajes: number; practicas: number; quizzes: number };

/** Filas por página en las listas largas. */
export const POR_PAGINA = 50;
export const MAX_NOTA = 2000;

export const CAUSAS: Record<string, string> = {
  tutor: "Instrucciones del tutor",
  manual: "Búsqueda en el manual",
  banco: "Banco de ejercicios",
  pantalla: "Pantalla",
  otra: "Otra",
};

export const SENALES: Record<string, string> = {
  pulgar: "Pulgar abajo",
  respaldo: "Sin respaldo en el manual",
  solucion: "Pidió la solución sin intentar",
  revisar: "Error de la IA por revisar",
};

const FORMATOS: Record<string, string> = {
  sintaxis: "Análisis sintáctico",
  puntuacion: "Puntuación",
  proposiciones: "Proposiciones",
  conjunciones: "Conjunciones",
  adjetivos: "Adjetivos",
  adverbios: "Adverbios",
  normativa: "Corrección normativa",
  redaccion: "Redacción",
  texto: "Respuesta escrita",
  eleccion: "Elección",
  marcar: "Marcar palabras",
  sopa: "Sopa de letras",
};
export const nombreFormato = (formato: string) => FORMATOS[formato] ?? formato;

export const SIN_VERSION = "sin-version";
export const nombreVersion = (version: string | null) => version && version !== SIN_VERSION ? version : "sin versión";
/** Solo el commit: el flujo se ve en el filtro, que necesita distinguirlos. */
export const versionCorta = (version: string | null) => version ? `Versión\u00a0${version.split(" ")[0]}` : "Sin versión";

/** El nombre, o el correo si no hay, y el código. Undefined si están ocultos. */
export const quienEs = ({ nombre, codigo, correo }: Pick<FilaAlumno, "nombre" | "codigo" | "correo">) =>
  [nombre ?? correo, codigo].filter(Boolean).join("\u00a0· ") || undefined;

/** El nombre y el código de cada número. Vacío si están ocultos. */
export type Nombres = ReadonlyMap<number, string>;

export function nombreAlumno({ alumno, ensayo }: { alumno: number; ensayo?: boolean }, nombres?: Nombres): string {
  return `${nombres?.get(alumno) ?? `Alumno ${String(alumno).padStart(2, "0")}`}${ensayo ? " (ensayo)" : ""}`;
}

export const PERIODOS: Record<string, string> = { "10m": "Últimos 10 min", hoy: "Hoy" };

/** Quiénes escribieron al tutor en los últimos 10 minutos o en el día de hoy en Lima. */
export function escribieron(filas: FilaAlumno[], periodo: string, ahora = new Date()): FilaAlumno[] {
  return filas.filter(({ escribio }) => escribio !== null
    && (periodo === "10m" ? ahora.getTime() - Date.parse(escribio) <= 10 * 60_000 : hoy(new Date(escribio)) === hoy(ahora)));
}

/** El uso por semana del curso. Lo de antes y lo de después sale solo si hubo; una semana, desde que empieza. */
export function usoPorSemana(uso: Uso[], ahora = new Date()) {
  const sumar = (nombre: string, dias: Uso[]) => ({
    nombre,
    mensajes: dias.reduce((n, dia) => n + dia.mensajes, 0),
    practicas: dias.reduce((n, dia) => n + dia.practicas, 0),
    quizzes: dias.reduce((n, dia) => n + dia.quizzes, 0),
  });
  const { semanas } = calendario;
  const antes = uso.filter(({ dia }) => dia < semanas[0].desde);
  const despues = uso.filter(({ dia }) => dia > semanas[semanas.length - 1].hasta);
  return [
    ...(antes.length ? [sumar("Antes del curso", antes)] : []),
    ...semanas.filter(({ desde }) => desde <= hoy(ahora)).map(({ semana, desde, hasta }) => sumar(`Semana ${semana}`, uso.filter(({ dia }) => dia >= desde && dia <= hasta))),
    ...(despues.length ? [sumar("Después del curso", despues)] : []),
  ];
}

/** Lo que escribió el alumno con lo que se le respondió. Regenerar deja más de una respuesta. */
export type Caso = { pregunta: TurnoEquipo | null; consulta?: Consulta; respuestas: TurnoEquipo[] };
export type Conversacion = { sesionId: string; alumno: number; ensayo: boolean; ultimo: string; casos: Caso[] };

export type Filtro = { senal?: string; error?: string; tema?: string; version?: string; marcadas?: string };

function preguntaDe({ paginas }: TurnoEquipo): string | null {
  const id = paginas && typeof paginas === "object" && !Array.isArray(paginas) ? paginas.pregunta_id : null;
  return typeof id === "string" ? id : null;
}

/** Agrupa los turnos por conversación, de la más reciente a la más antigua. El tema y las señales salen de lib/panel, igual que en la sala docente. */
export function armarConversaciones(turnos: TurnoEquipo[]): Conversacion[] {
  // Si llega un turno mientras se lee por tramos, el siguiente repite una fila.
  const unicos = [...new Map(turnos.map((turno) => [turno.turno_id, turno])).values()]
    .sort((a, b) => Date.parse(a.creado) - Date.parse(b.creado) || Number(a.rol === "assistant") - Number(b.rol === "assistant"));
  const porTurno = new Map(consultas(unicos.map((turno) => ({ ...turno, alumno: String(turno.alumno), de_demo: turno.ensayo })))
    .map((consulta) => [consulta.turnoId, consulta]));
  const sesiones = new Map<string, Conversacion>();
  for (const turno of unicos) {
    const actual = sesiones.get(turno.sesion_id)
      ?? { sesionId: turno.sesion_id, alumno: turno.alumno, ensayo: turno.ensayo, ultimo: "", casos: [] };
    sesiones.set(turno.sesion_id, actual);
    actual.ultimo = turno.creado;
    if (turno.rol === "user") {
      actual.casos.push({ pregunta: turno, consulta: porTurno.get(turno.turno_id), respuestas: [] });
      continue;
    }
    const pregunta = preguntaDe(turno);
    let caso = actual.casos.find((item) => pregunta && item.pregunta?.turno_id === pregunta) ?? actual.casos.at(-1);
    if (!caso) actual.casos.push(caso = { pregunta: null, respuestas: [] });
    caso.respuestas.push(turno);
  }
  return [...sesiones.values()].sort((a, b) => Date.parse(b.ultimo) - Date.parse(a.ultimo));
}

const respuestaCumple = (respuesta: TurnoEquipo, { version, marcadas }: Filtro) =>
  (!version || (respuesta.version ?? SIN_VERSION) === version) && (!marcadas || respuesta.causa !== null);

function cumple({ pregunta, consulta, respuestas }: Caso, filtro: Filtro): boolean {
  const { senal, error, tema, version, marcadas } = filtro;
  if (senal === "pulgar" && pregunta?.valoracion !== -1) return false;
  if (senal === "respaldo" && !respuestas.some(({ sin_respaldo }) => sin_respaldo)) return false;
  if (senal === "solucion" && !consulta?.sinIntentar) return false;
  if (senal === "revisar" && !(pregunta?.tipo_error && pregunta.validado === null)) return false;
  if (error && pregunta?.tipo_error !== error) return false;
  if (tema && consulta?.tema.id !== tema) return false;
  // La versión y la marca tienen que ser de la misma respuesta.
  return !(version || marcadas) || respuestas.some((respuesta) => respuestaCumple(respuesta, filtro));
}

/** Las conversaciones donde un mismo caso cumple todos los filtros. */
export function filtrar(lista: Conversacion[], filtro: Filtro): Conversacion[] {
  if (!Object.values(filtro).some(Boolean)) return lista;
  return lista.filter(({ casos }) => casos.some((caso) => cumple(caso, filtro)));
}

/** El mensaje que hizo salir la conversación con ese filtro, el más reciente si hay varios. Sin filtro, el último. */
export function turnoQueCumple({ casos }: Conversacion, filtro: Filtro): string | undefined {
  const caso = casos.findLast((item) => cumple(item, filtro));
  if (!caso) return undefined;
  const { senal, error, tema, version, marcadas } = filtro;
  const respuesta = senal === "respaldo" ? caso.respuestas.findLast(({ sin_respaldo }) => sin_respaldo)
    : !(senal || error || tema) && (version || marcadas) ? caso.respuestas.findLast((item) => respuestaCumple(item, filtro)) : null;
  return (respuesta ?? caso.pregunta ?? caso.respuestas.at(-1))?.turno_id;
}

/** Lo que se puede elegir en cada filtro: solo valores que aparecen en alguna conversación. */
export function opcionesDeFiltro(lista: Conversacion[]) {
  const casos = lista.flatMap((conversacion) => conversacion.casos);
  const ordenar = (valores: Map<string, string>) => [...valores].sort((a, b) => a[1].localeCompare(b[1], "es"));
  const errores = casos.flatMap(({ pregunta }) => pregunta?.tipo_error ?? []);
  return {
    temas: ordenar(new Map(casos.flatMap(({ consulta }) => consulta ? [[consulta.tema.id, consulta.tema.nombre] as const] : []))),
    errores: ordenar(new Map(errores.map((tipo) => [tipo, tipo]))),
    versiones: ordenar(new Map(casos.flatMap(({ respuestas }) => respuestas.map(({ version }) => [version ?? SIN_VERSION, nombreVersion(version)] as const)))),
  };
}

const PASOS: Record<string, string> = { principal: "en la pregunta", comprobacion: "en el caso parecido", cierre: "en el cierre" };

/** «principal:3» → «en la pregunta, con la ayuda 3». Un paso que no se conozca sale tal cual. */
export function nombrePaso(paso: string): string {
  if (paso === "listo") return "resuelto, sin pasar al siguiente";
  const [fase, nivel] = paso.split(":");
  if (!PASOS[fase]) return paso;
  return fase === "cierre" ? PASOS.cierre : `${PASOS[fase]}, ${nivel === "0" ? "sin ayuda" : `con la ayuda ${nivel}`}`;
}

/** Un objeto {clave: cantidad} de la base, del más al menos frecuente. */
export function conteo(dato: Json): [string, number][] {
  if (!dato || typeof dato !== "object" || Array.isArray(dato)) return [];
  return Object.entries(dato).map(([clave, n]): [string, number] => [clave, Number(n) || 0]).sort((a, b) => b[1] - a[1]);
}

type PreguntaEncuesta = { id: string; parte?: string; consigna?: string; opciones?: { id: string; texto: string }[] | null };
const preguntasDe = (dato: Json) => (Array.isArray(dato) ? dato : []) as PreguntaEncuesta[];
export type TotalPregunta = { id: string; parte: string; consigna: string; opciones: { id: string; texto: string; total: number }[] };

/** Las preguntas de la encuesta con el total de cada opción, también las que nadie eligió. */
export function totalesEncuesta({ preguntas, totales }: Pick<FilaEncuesta, "preguntas" | "totales">): TotalPregunta[] {
  const cuentas = (totales ?? {}) as Record<string, Record<string, number>>;
  return preguntasDe(preguntas).map(({ id, parte = "", consigna = "", opciones }) => {
    const cuenta = cuentas[id] ?? {};
    // Las de número no tienen opciones: cada valor escrito es una.
    const posibles = opciones ?? Object.keys(cuenta).sort((a, b) => Number(a) - Number(b)).map((valor) => ({ id: valor, texto: valor }));
    return { id, parte, consigna, opciones: posibles.map((opcion) => ({ id: opcion.id, texto: opcion.texto, total: cuenta[opcion.id] ?? 0 })) };
  });
}

/** Lo que contestó una persona, con el texto de cada opción. Lo que dejó en blanco también sale. */
export function respuestasEncuesta(preguntas: Json, encuesta: Json): { id: string; consigna: string; respuesta: string }[] {
  const dadas = (encuesta ?? {}) as Record<string, string | string[]>;
  return preguntasDe(preguntas).map(({ id, consigna = "", opciones }) => ({
    id,
    consigna,
    respuesta: [dadas[id] ?? []].flat().map((valor) => opciones?.find((opcion) => opcion.id === valor)?.texto ?? valor).join("; ") || "Sin responder",
  }));
}
