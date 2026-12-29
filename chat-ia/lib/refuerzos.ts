/** Cómo se reforzó un tema con el grupo. La base acepta solo estos identificadores. */
export const FORMAS = [
  ["explicacion", "Explicación"],
  ["ejercicios", "Ejercicios en clase"],
  ["grupo", "Trabajo en grupo"],
  ["tarea", "Tarea"],
] as const;

export const APAGA_DATOS_PRUEBA = "Apaga los datos de prueba para marcar.";

/** Lo que muestra la tarjeta. `deHoy`: ese día ya no se marca otra vez, y solo ese día se deshace. */
export type Marca = { id: string; dia: string; deHoy: boolean };

const DIA = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "long", timeZone: "UTC" });

/** «6 de enero», de una fecha AAAA-MM-DD que ya es la de Lima. */
export function diaTrabajado(fecha: string): string {
  return DIA.format(new Date(fecha));
}
