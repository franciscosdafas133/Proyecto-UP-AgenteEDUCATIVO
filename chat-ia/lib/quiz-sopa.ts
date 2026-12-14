// Sopa de letras del Quiz Práctico: el alumno marca la primera y la última letra de cada palabra.
// La respuesta que se guarda es la lista de palabras («despacio, ya, …»); el servidor la califica.

export type Celda = readonly [fila: number, columna: number];

export function filasSopa(texto: string): string[] {
  return texto.split("\n").map((fila) => fila.trim().toUpperCase()).filter(Boolean);
}

export function palabrasDeValor(valor: string | undefined): string[] {
  return (valor ?? "").split(",").map((p) => p.trim()).filter(Boolean);
}

function letras(palabra: string): string {
  return palabra.normalize("NFD").replace(/\p{Mn}/gu, "").toUpperCase();
}

/** Celdas en línea recta (horizontal, vertical o diagonal) de inicio a fin; null si no es recta o es una sola letra. */
export function tramoSopa(inicio: Celda, fin: Celda): Celda[] | null {
  const dy = fin[0] - inicio[0];
  const dx = fin[1] - inicio[1];
  if ((dy === 0 && dx === 0) || (dy !== 0 && dx !== 0 && Math.abs(dy) !== Math.abs(dx))) return null;
  const largo = Math.max(Math.abs(dy), Math.abs(dx)) + 1;
  return Array.from({ length: largo }, (_, i) => [inicio[0] + Math.sign(dy) * i, inicio[1] + Math.sign(dx) * i] as const);
}

export function palabraEnTramo(filas: string[], tramo: Celda[]): string {
  return tramo.map(([y, x]) => filas[y]?.[x] ?? "").join("");
}

/** Primera aparición de la palabra en la cuadrícula, en cualquiera de las ocho direcciones. */
export function buscarEnSopa(filas: string[], palabra: string): Celda[] | null {
  const buscada = letras(palabra);
  if (buscada.length < 2) return null;
  const direcciones = [[0, 1], [1, 0], [1, 1], [-1, 1], [0, -1], [-1, 0], [-1, -1], [1, -1]] as const;
  for (let y = 0; y < filas.length; y++) {
    for (let x = 0; x < filas[y].length; x++) {
      for (const [dy, dx] of direcciones) {
        const tramo = tramoSopa([y, x], [y + dy * (buscada.length - 1), x + dx * (buscada.length - 1)]);
        if (tramo && palabraEnTramo(filas, tramo) === buscada) return tramo;
      }
    }
  }
  return null;
}
