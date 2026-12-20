// T15: conteo semanal de intentos bloqueados para el panel docente (intentos_seguridad_docente).
// Son conteos globales por día y tipo: no identifican alumnos ni secciones.

export type FilaIntento = { dia: string; tipo: string; total: number };

const NOMBRES: Record<string, string> = {
  detector: "detector",
  canario: "canario",
  filtro_salida: "filtro",
  corrector_invalido: "corrector",
  cupo: "cupo",
  tamano: "tamaño",
};
const ORDEN = Object.keys(NOMBRES);

/** «Intentos bloqueados esta semana: N (detector X, filtro Y, …)», o null si no hay filas que mostrar. */
export function resumirIntentos(filas: unknown): string | null {
  if (!Array.isArray(filas)) return null;
  const porTipo = new Map<string, number>();
  for (const fila of filas as Partial<FilaIntento>[]) {
    const total = Number(fila?.total);
    if (typeof fila?.tipo !== "string" || !Number.isFinite(total) || total <= 0) continue;
    porTipo.set(fila.tipo, (porTipo.get(fila.tipo) ?? 0) + total);
  }
  const total = [...porTipo.values()].reduce((suma, n) => suma + n, 0);
  if (total === 0) return null;
  const detalle = [...porTipo.entries()]
    .sort(([a], [b]) => (ORDEN.indexOf(a) + 1 || 99) - (ORDEN.indexOf(b) + 1 || 99))
    .map(([tipo, n]) => `${NOMBRES[tipo] ?? tipo} ${n}`)
    .join(", ");
  return `Intentos bloqueados esta semana: ${total} (${detalle})`;
}
