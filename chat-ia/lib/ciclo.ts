// En qué parte del ciclo cae una fecha. Todo sale del calendario del curso, que puede cambiar cada semana.
import calendario from "./calendario-2027-0.json";
import { proximaEvaluacion } from "./calendario";
import { enPalabras, inicioDe, nombreEvaluacion } from "./inicio";

export type Prueba = { nombre: string; corto: string };
export type Dia = {
  fecha: string;
  /** De 1 (lunes) a 5 (viernes). */
  columna: number;
  estado: "pasado" | "hoy" | "futuro";
  sinClase: boolean;
  evaluaciones: Prueba[];
};
export type Semana = {
  numero: number;
  estado: "terminada" | "actual" | "por empezar";
  evaluaciones: Prueba[];
  dias: Dia[];
};
export type Ciclo = {
  titulo: string;
  /** Vacío fuera del curso. */
  rango: string;
  hoy: string[];
  proxima: { cuando: string; que: string } | null;
  semanas: Semana[];
};

const siguiente = (fecha: string) => new Date(Date.parse(fecha) + 86_400_000).toISOString().slice(0, 10);

/** «Práctica calificada 1» no cabe en una casilla: queda «PC1»; «Examen parcial», «Parcial». */
const corto = (nombre: string) =>
  nombre.replace("Práctica calificada ", "PC").replace(/^Examen (.)/, (_, letra: string) => letra.toUpperCase());

function evaluacionesEntre(desde: string, hasta: string): Prueba[] {
  return calendario.evaluaciones
    .filter(({ fecha }) => desde <= fecha && fecha <= hasta)
    .sort((a, b) => a.fecha.localeCompare(b.fecha))
    .map(({ id }) => ({ nombre: nombreEvaluacion(id), corto: corto(nombreEvaluacion(id)) }));
}

function diasDe(desde: string, hasta: string, hoy: string): Dia[] {
  const dias: Dia[] = [];
  for (let fecha = desde; fecha <= hasta; fecha = siguiente(fecha)) {
    const columna = new Date(fecha).getUTCDay();
    if (columna % 6 === 0) continue;
    dias.push({
      fecha,
      columna,
      estado: fecha < hoy ? "pasado" : fecha === hoy ? "hoy" : "futuro",
      sinClase: calendario.sin_clase.includes(fecha),
      evaluaciones: evaluacionesEntre(fecha, fecha),
    });
  }
  return dias;
}

function rangoDe(desde: string, hasta: string): string {
  const diaYMes = (fecha: string) => enPalabras(fecha).replace(/^\S+ /, "");
  const mismoMes = desde.slice(0, 7) === hasta.slice(0, 7);
  return `del ${mismoMes ? Number(desde.slice(-2)) : diaYMes(desde)} al ${diaYMes(hasta)}`;
}

export function cicloDe(fecha: string): Ciclo {
  const inicio = inicioDe(fecha);
  const actual = calendario.semanas.find(({ desde, hasta }) => desde <= fecha && fecha <= hasta);
  const proxima = proximaEvaluacion(fecha);

  return {
    titulo: actual ? `Semana ${actual.semana} de ${calendario.semanas.length}` : inicio.titulo,
    rango: actual ? rangoDe(actual.desde, actual.hasta) : "",
    hoy: inicio.hoy,
    // La de hoy ya sale en «Hoy».
    proxima: !proxima || proxima.fecha === fecha
      ? null
      : proxima.fecha === siguiente(fecha)
        ? { cuando: "Mañana", que: nombreEvaluacion(proxima.id) }
        : { cuando: "Próxima evaluación", que: inicio.evaluacion! },
    semanas: calendario.semanas.map(({ semana, desde, hasta }) => ({
      numero: semana,
      estado: hasta < fecha ? "terminada" : desde <= fecha ? "actual" : "por empezar",
      evaluaciones: evaluacionesEntre(desde, hasta),
      dias: diasDe(desde, hasta, fecha),
    })),
  };
}
