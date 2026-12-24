// Vista del desarrollador: tipos y cálculos. Funciones puras sobre lo que devuelve la base, que ya no trae
// nombre, código ni correo: cada alumno es un número.
import { consultas, type Consulta } from "./panel";
import type { Database, Json } from "./supabase/database.types";

type Funciones = Database["public"]["Functions"];
export type TurnoEquipo = Funciones["equipo_turnos"]["Returns"][number];
export type Marcada = Funciones["equipo_marcadas"]["Returns"][number];
export type FilaEjercicio = Funciones["equipo_practica"]["Returns"][number];
export type FilaPregunta = Funciones["equipo_quiz"]["Returns"][number];
export type FilaEncuesta = Funciones["equipo_encuesta"]["Returns"][number];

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
  correccion: "Corrección",
  marcar: "Marcar palabras",
  sopa: "Sopa de letras",
  opcion: "Opción",
  tildes: "Tildes",
};
export const nombreFormato = (formato: string) => FORMATOS[formato] ?? formato;

export const SIN_VERSION = "sin-version";
export const nombreVersion = (version: string | null) => version && version !== SIN_VERSION ? version : "sin versión";

export function nombreAlumno({ alumno, ensayo }: { alumno: number; ensayo?: boolean }): string {
  return `Alumno ${String(alumno).padStart(2, "0")}${ensayo ? " (ensayo)" : ""}`;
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

function cumple({ pregunta, consulta, respuestas }: Caso, { senal, error, tema, version, marcadas }: Filtro): boolean {
  if (senal === "pulgar" && pregunta?.valoracion !== -1) return false;
  if (senal === "respaldo" && !consulta?.sinSoporte) return false;
  if (senal === "solucion" && !consulta?.sinIntentar) return false;
  if (senal === "revisar" && !(pregunta?.tipo_error && pregunta.validado === null)) return false;
  if (error && pregunta?.tipo_error !== error) return false;
  if (tema && consulta?.tema.id !== tema) return false;
  // La versión y la marca tienen que ser de la misma respuesta.
  return !(version || marcadas) || respuestas.some((respuesta) =>
    (!version || (respuesta.version ?? SIN_VERSION) === version) && (!marcadas || respuesta.causa !== null));
}

/** Las conversaciones donde un mismo caso cumple todos los filtros. */
export function filtrar(lista: Conversacion[], filtro: Filtro): Conversacion[] {
  if (!Object.values(filtro).some(Boolean)) return lista;
  return lista.filter(({ casos }) => casos.some((caso) => cumple(caso, filtro)));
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

export type TotalPregunta = { id: string; parte: string; consigna: string; opciones: { id: string; texto: string; total: number }[] };

/** Las preguntas de la encuesta con el total de cada opción, también las que nadie eligió. */
export function totalesEncuesta({ preguntas, totales }: Pick<FilaEncuesta, "preguntas" | "totales">): TotalPregunta[] {
  const lista = (Array.isArray(preguntas) ? preguntas : []) as { id: string; parte?: string; consigna?: string; opciones?: { id: string; texto: string }[] | null }[];
  const cuentas = (totales ?? {}) as Record<string, Record<string, number>>;
  return lista.map(({ id, parte = "", consigna = "", opciones }) => {
    const cuenta = cuentas[id] ?? {};
    // Las de número no tienen opciones: cada valor escrito es una.
    const posibles = opciones ?? Object.keys(cuenta).sort((a, b) => Number(a) - Number(b)).map((valor) => ({ id: valor, texto: valor }));
    return { id, parte, consigna, opciones: posibles.map((opcion) => ({ id: opcion.id, texto: opcion.texto, total: cuenta[opcion.id] ?? 0 })) };
  });
}
