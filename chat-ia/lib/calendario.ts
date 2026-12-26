// Qué se ha visto en clase según el calendario del curso.
// El tutor usa la misma regla en workflow/arquitectura/material/calendario_curso.py.
import calendario from "./calendario-2027-0.json";

export type Visto = [tema: string, subtema: string];

export type Evaluacion = { id: string; fecha: string; entra: Visto[] };

export const FECHA_PRUEBA_DESDE = "2027-01-04";
export const FECHA_PRUEBA_HASTA = "2027-02-18";

const FECHAS_PRUEBA_LISTA: string[] = [];
for (let ms = Date.parse(FECHA_PRUEBA_DESDE); ms <= Date.parse(FECHA_PRUEBA_HASTA); ms += 86_400_000) {
  FECHAS_PRUEBA_LISTA.push(new Date(ms).toISOString().slice(0, 10));
}
export const FECHAS_PRUEBA: readonly string[] = FECHAS_PRUEBA_LISTA;
const FECHAS_PRUEBA_VALIDAS = new Set(FECHAS_PRUEBA);

/** Devuelve la fecha (AAAA-MM-DD) si es un día real entre el 4/1 y el 18/2/2027; si no, null. */
export function fechaPruebaValida(valor: unknown): string | null {
  return typeof valor === "string" && FECHAS_PRUEBA_VALIDAS.has(valor) ? valor : null;
}

const FECHA_LIMA = new Intl.DateTimeFormat("en-US", {
  timeZone: calendario.zona_horaria,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

/** La fecha en Lima, «AAAA-MM-DD». El servidor corre en UTC: desde las 7 p. m. de Lima ya cree que es mañana. */
export function hoy(ahora: Date = new Date()): string {
  const partes = Object.fromEntries(FECHA_LIMA.formatToParts(ahora).map((parte) => [parte.type, parte.value]));
  return `${partes.year}-${partes.month}-${partes.day}`;
}

// Las fechas se comparan como texto: con hora incluida, un tema contaría como visto el mismo día de su clase.
function exigirFecha(fecha: string): void {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) throw new Error(`La fecha va como AAAA-MM-DD: ${fecha}`);
}

/** Pares [tema, subtema] vistos en esa fecha. Cada uno cuenta desde el día siguiente a su última clase. */
export function vistos(fecha: string): Visto[] {
  exigirFecha(fecha);
  return calendario.contenidos
    .filter(({ clases }) => clases.every((clase) => clase < fecha))
    .map(({ tema, subtema }) => [tema, subtema]);
}

/** La primera evaluación desde esa fecha, incluida la de ese mismo día, y lo que entra. null si ya no queda. */
export function proximaEvaluacion(fecha: string): Evaluacion | null {
  exigirFecha(fecha);
  const [proxima] = calendario.evaluaciones
    .filter((evaluacion) => evaluacion.fecha >= fecha)
    .sort((a, b) => a.fecha.localeCompare(b.fecha));
  return proxima ? { id: proxima.id, fecha: proxima.fecha, entra: vistos(proxima.fecha) } : null;
}
