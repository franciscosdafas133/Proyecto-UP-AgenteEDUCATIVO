// Temas del curso: salen de lib/curso.json, que también lee el motor socrático en Python.
// Los rangos salen de los encabezados de sección del manual. Cada curso nuevo
// trae su propio curso.json: el panel, el repaso y la práctica solo dependen de esta forma.
import curso from "./curso.json";
import { paginaImpresa } from "./pagina-impresa";

export type Tema = {
  id: string;
  nombre: string;
  bloque: string;
  desde: number;
  hasta: number;
  // Palabras con las que un alumno pide una práctica de este tema.
  claves: string[];
};

export const TEMAS: Tema[] = curso.temas;

export const SIN_TEMA: Tema = {
  id: "sin-tema",
  nombre: "Sin tema del manual",
  bloque: "Otro",
  desde: 0,
  hasta: 0,
  claves: [],
};

export function temaPorId(id: string | null | undefined): Tema | undefined {
  if (!id) return undefined;
  return id === SIN_TEMA.id ? SIN_TEMA : TEMAS.find((tema) => tema.id === id);
}

export function temaDePagina(pagina: number): Tema | undefined {
  return TEMAS.find((tema) => pagina >= tema.desde && pagina <= tema.hasta);
}

// Tema de una respuesta: el que más se repite entre las páginas recuperadas.
// En empate gana el de la primera página, que es la de mejor puntaje.
export function temaDePaginas(paginas: number[]): Tema | undefined {
  const cuenta = new Map<string, { tema: Tema; n: number; orden: number }>();
  paginas.forEach((pagina, orden) => {
    const tema = temaDePagina(pagina);
    if (!tema) return;
    const previo = cuenta.get(tema.id);
    if (previo) previo.n += 1;
    else cuenta.set(tema.id, { tema, n: 1, orden });
  });
  let mejor: { tema: Tema; n: number; orden: number } | undefined;
  for (const fila of cuenta.values()) {
    if (!mejor || fila.n > mejor.n || (fila.n === mejor.n && fila.orden < mejor.orden)) mejor = fila;
  }
  return mejor?.tema;
}

export function normalizar(texto: string): string {
  return texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

// Tema de una práctica a partir de lo que pidió el alumno («tildes», «la coma»).
// Gana la clave más larga, para que «punto y coma» no caiga en «coma».
export function temaDeTexto(texto: string): Tema | undefined {
  const limpio = normalizar(texto);
  let mejor: { tema: Tema; largo: number } | undefined;
  for (const tema of TEMAS) {
    for (const clave of [...tema.claves, normalizar(tema.nombre)]) {
      if (limpio.includes(normalizar(clave)) && (!mejor || clave.length > mejor.largo)) {
        mejor = { tema, largo: clave.length };
      }
    }
  }
  return mejor?.tema;
}

// Tipo de error de etiquetar.py → tema del manual. Solo para los tipos con un tema claro;
// «Análisis sintáctico», «Concordancia» o «Categorías gramaticales» abarcan varios.
const TEMA_DE_ERROR: Record<string, string> = {
  "Acentuación": "acentuacion",
  "Puntuación": "coma",
  "Ortografía de letras": "letras",
  "Nexos y conectores": "nexos",
  "Voz pasiva": "voz-pasiva",
  "Párrafo y oración": "estructura",
  "Registro formal": "correo",
};

export function temaDeError(tipo: string | null | undefined): Tema | undefined {
  return tipo ? temaPorId(TEMA_DE_ERROR[tipo]) : undefined;
}

export function paginasDeTema(tema: Tema): string {
  const desde = paginaImpresa(tema.desde);
  const hasta = paginaImpresa(tema.hasta);
  if (desde === null || hasta === null) return "";
  return desde === hasta ? `p. ${desde}` : `pp. ${desde}–${hasta}`;
}
