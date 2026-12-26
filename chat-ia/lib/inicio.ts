// Lo que muestra el inicio según el calendario del curso. Corre en el servidor: la fecha nunca es la del teléfono.
import calendario from "./calendario-2027-0.json";
import { proximaEvaluacion } from "./calendario";

export type Inicio = {
  /** Fecha en Lima (AAAA-MM-DD) con la que el servidor calculó este inicio. */
  fecha: string;
  titulo: string;
  /** Vacío fuera del curso. */
  hoy: string[];
  semana: string[];
  evaluacion: string | null;
  preguntas: string[];
  /** El último tema dictado por completo: es el que se ofrece en la práctica y en el quiz. */
  tema: string | null;
};

// Cómo se llama cada contenido del calendario y qué duda suya responde el manual.
// Las tareas de ortografía no llevan pregunta: el manual solo trae ejercicios.
const CONTENIDOS: Record<string, { nombre: string; pregunta?: string }> = {
  "estructura/estructura textual": { nombre: "Estructura del texto", pregunta: "¿Cómo se separan las oraciones dentro de un párrafo?" },
  "acentuacion/reglas generales, diptongos, hiatos y triptongos": { nombre: "Reglas de tildes, diptongos, hiatos y triptongos", pregunta: "¿Cuándo llevan tilde las palabras agudas?" },
  "acentuacion/tilde diacrítica y palabras compuestas": { nombre: "Tilde diacrítica y palabras compuestas", pregunta: "¿Qué es la tilde diacrítica y cuándo se usa?" },
  "letras/ortografía 1": { nombre: "Ortografía 1" },
  "letras/ortografía 2": { nombre: "Ortografía 2" },
  "sustantivo/sustantivo": { nombre: "Sustantivo", pregunta: "¿Cómo se forma el plural de los sustantivos?" },
  "adjetivo/clases": { nombre: "Clases de adjetivos", pregunta: "¿Qué clases de adjetivos hay?" },
  "adjetivo/grados": { nombre: "Grados del adjetivo", pregunta: "¿Cuáles son los grados del adjetivo?" },
  "articulo/artículo": { nombre: "Artículo", pregunta: "¿Por qué se usa el artículo «el» en «el arma»?" },
  "adverbio/adverbio": { nombre: "Adverbio", pregunta: "¿Por qué el adverbio no cambia de género ni de número?" },
  "pronombres/pronombre": { nombre: "Pronombre", pregunta: "¿Qué clases de pronombres hay?" },
  "verbo/accidentes": { nombre: "Accidentes del verbo", pregunta: "¿Cuáles son los accidentes gramaticales del verbo?" },
  "verbo/conjugación irregular": { nombre: "Verbos irregulares", pregunta: "¿Cómo sé si un verbo es irregular?" },
  "verboides/verboides": { nombre: "Verboides", pregunta: "¿En qué se diferencian el infinitivo, el gerundio y el participio?" },
  "nexos/conjunciones": { nombre: "Conjunciones", pregunta: "¿Para qué sirven las conjunciones?" },
  "nexos/preposiciones": { nombre: "Preposiciones", pregunta: "¿Para qué sirven las preposiciones?" },
  "coma/puntuación": { nombre: "La coma", pregunta: "¿Cuándo lleva coma el vocativo?" },
  "punto-y-coma/puntuación": { nombre: "Punto y coma y dos puntos", pregunta: "¿Cuándo se usa el punto y coma?" },
  "oracion/oración, proposición y locución": { nombre: "Oración, proposición y locución", pregunta: "¿En qué se diferencian una oración y una proposición?" },
  "sujeto/sujeto": { nombre: "Sujeto", pregunta: "¿Cómo reconozco el sujeto de una oración?" },
  "objetos/objeto directo e indirecto": { nombre: "Objeto directo e indirecto", pregunta: "¿Cómo distingo el objeto directo del indirecto?" },
  "circunstancial/complemento circunstancial": { nombre: "Complemento circunstancial", pregunta: "¿Qué indica el complemento circunstancial?" },
  "predicativos/predicativo subjetivo": { nombre: "Predicativo subjetivo", pregunta: "¿Qué es el predicativo subjetivo?" },
  "predicativos/predicativo objetivo": { nombre: "Predicativo objetivo", pregunta: "¿Qué es el predicativo objetivo?" },
  "voz-pasiva/voz pasiva": { nombre: "Voz pasiva", pregunta: "¿Cómo paso una oración a voz pasiva?" },
};

const EVALUACIONES: Record<string, string> = {
  "practica-1": "Práctica calificada 1",
  "practica-2": "Práctica calificada 2",
  "practica-3": "Práctica calificada 3",
  parcial: "Examen parcial",
  final: "Examen final",
};
export const nombreEvaluacion = (id: string) => EVALUACIONES[id] ?? id;

const FECHA = new Intl.DateTimeFormat("es-PE", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
export const enPalabras = (fecha: string) => FECHA.format(new Date(fecha)).replace(",", "");

type Contenido = { tema: string; subtema: string; clases: string[]; tarea?: boolean };
const contenidos: Contenido[] = calendario.contenidos;
const detalle = ({ tema, subtema }: Contenido) => CONTENIDOS[`${tema}/${subtema}`];

/** Lo que el calendario pone entre dos fechas, incluidas ambas. */
function programa(desde: string, hasta: string): string[] {
  const entra = (clase: string) => clase >= desde && clase <= hasta;
  return [
    ...contenidos.filter(({ clases }) => clases.some(entra))
      .map((c) => (detalle(c)?.nombre ?? c.subtema) + (c.tarea ? " (tarea)" : "")),
    ...(calendario.analisis_de_texto.some(entra) ? ["Análisis de texto"] : []),
    ...(entra(calendario.repaso_general) ? ["Repaso general"] : []),
  ];
}

export function inicioDe(fecha: string): Inicio {
  const { semanas } = calendario;
  const semana = semanas.find(({ desde, hasta }) => desde <= fecha && fecha <= hasta);
  const proxima = proximaEvaluacion(fecha);
  const evaluacion = proxima && nombreEvaluacion(proxima.id);

  let hoy: string[] = [];
  if (semana) {
    hoy = programa(fecha, fecha);
    if (proxima?.fecha === fecha) hoy.push(evaluacion!);
    const finDeSemana = new Date(fecha).getUTCDay() % 6 === 0;
    if (!hoy.length) hoy = [finDeSemana || calendario.sin_clase.includes(fecha) ? "No hay clase" : "Sin tema nuevo"];
  }

  // Se puede preguntar por un tema desde el día de su primera clase; los de la semana van antes que los anteriores.
  const dictados = contenidos.filter(({ clases, tarea }) => !tarea && clases.some((clase) => clase <= fecha));
  const deLaSemana = dictados.filter(({ clases }) => clases.some((clase) => semana && clase >= semana.desde && clase <= fecha));
  // La práctica y el quiz abarcan el tema entero: se espera a que se dicten todas sus partes.
  const completos = dictados.filter(({ tema }) =>
    contenidos.every((c) => c.tema !== tema || c.clases.every((clase) => clase <= fecha)));

  return {
    fecha,
    titulo: semana
      ? `Semana ${semana.semana} · del ${Number(semana.desde.slice(-2))} al ${enPalabras(semana.hasta).replace(/^\S+ /, "")}`
      : fecha < semanas[0].desde
        ? `Las clases empiezan el ${enPalabras(semanas[0].desde)}`
        : "El curso terminó. Puedes seguir repasando.",
    hoy,
    semana: semana ? programa(semana.desde, semana.hasta) : [],
    evaluacion: proxima && `${evaluacion} · ${proxima.fecha === fecha ? "hoy" : enPalabras(proxima.fecha)}`,
    preguntas: (deLaSemana.length ? deLaSemana : dictados).slice(-3).reverse()
      .flatMap((c) => detalle(c)?.pregunta ?? []),
    tema: completos.at(-1)?.tema ?? null,
  };
}
