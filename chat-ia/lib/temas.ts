// Temas del manual de Nivelación en Lenguaje (material-nivelacion-2026-1).
// Los rangos salen de los encabezados de sección del manual. Cada curso nuevo
// trae su propia lista: el panel del docente solo depende de esta forma.

export type Tema = {
  id: string;
  nombre: string;
  bloque: string;
  desde: number;
  hasta: number;
  // Palabras con las que un alumno pide una práctica de este tema.
  claves: string[];
};

export const TEMAS: Tema[] = [
  { id: "estructura", nombre: "Párrafo y oración", bloque: "Texto", desde: 5, hasta: 11, claves: ["parrafo", "estructura textual", "idea principal", "oracion completa", "punto y seguido"] },
  { id: "acentuacion", nombre: "Acentuación", bloque: "Ortografía", desde: 12, hasta: 19, claves: ["tilde", "acentu", "agud", "grave", "llana", "esdrujul", "hiato", "diptongo", "diacritic"] },
  { id: "sustantivo", nombre: "Sustantivo", bloque: "Gramática", desde: 20, hasta: 24, claves: ["sustantiv", "plural"] },
  { id: "adjetivo", nombre: "Adjetivo", bloque: "Gramática", desde: 25, hasta: 32, claves: ["adjetiv", "superlativ"] },
  { id: "articulo", nombre: "Artículo", bloque: "Gramática", desde: 33, hasta: 36, claves: ["articulo", "contraccion"] },
  { id: "adverbio", nombre: "Adverbio", bloque: "Gramática", desde: 37, hasta: 42, claves: ["adverbi"] },
  { id: "pronombres", nombre: "Pronombres", bloque: "Gramática", desde: 43, hasta: 50, claves: ["pronombre", "leismo", "laismo", "loismo"] },
  { id: "verbo", nombre: "Verbo", bloque: "Gramática", desde: 51, hasta: 63, claves: ["verbo", "conjuga", "tiempo verbal", "haber", "modo subjuntivo"] },
  { id: "verboides", nombre: "Verboides", bloque: "Gramática", desde: 64, hasta: 69, claves: ["verboide", "gerundio", "participio", "infinitivo"] },
  { id: "nexos", nombre: "Nexos: conjunciones y preposiciones", bloque: "Gramática", desde: 70, hasta: 79, claves: ["nexo", "conjuncion", "preposicion", "porque", "por que", "sino", "si no", "conector"] },
  { id: "coma", nombre: "Puntuación: la coma", bloque: "Puntuación", desde: 80, hasta: 84, claves: ["coma", "vocativo", "enumeracion"] },
  { id: "punto-y-coma", nombre: "Puntuación: punto y coma y dos puntos", bloque: "Puntuación", desde: 85, hasta: 89, claves: ["punto y coma", "dos puntos", "puntuacion"] },
  { id: "oracion", nombre: "Oración, proposición y locución", bloque: "Sintaxis", desde: 90, hasta: 97, claves: ["proposicion", "locucion", "subordina", "coordina", "yuxtapo", "oracion compuesta", "oracion simple"] },
  { id: "sujeto", nombre: "Sujeto", bloque: "Sintaxis", desde: 98, hasta: 103, claves: ["sujeto", "modificador directo", "aposicion"] },
  { id: "objetos", nombre: "Objeto directo e indirecto", bloque: "Sintaxis", desde: 104, hasta: 109, claves: ["objeto directo", "objeto indirecto", "predicado"] },
  { id: "circunstancial", nombre: "Complemento circunstancial", bloque: "Sintaxis", desde: 110, hasta: 114, claves: ["circunstancia", "circunstancial"] },
  { id: "predicativos", nombre: "Predicativo subjetivo y objetivo", bloque: "Sintaxis", desde: 115, hasta: 119, claves: ["predicativo"] },
  { id: "voz-pasiva", nombre: "Voz pasiva", bloque: "Sintaxis", desde: 120, hasta: 126, claves: ["pasiva", "voz activa", "se impersonal"] },
  { id: "letras", nombre: "Ortografía de letras (b/v, c/s/z, g/j)", bloque: "Ortografía", desde: 127, hasta: 130, claves: ["b/v", "b o v", "c/s/z", "g/j", "homofon"] },
  { id: "correo", nombre: "Correo electrónico formal", bloque: "Texto", desde: 131, hasta: 133, claves: ["correo", "email", "e-mail"] },
  { id: "lecturas", nombre: "Lecturas", bloque: "Texto", desde: 134, hasta: 156, claves: ["lectura", "comprension"] },
  { id: "repaso", nombre: "Ejercicios de repaso", bloque: "Repaso", desde: 157, hasta: 167, claves: ["repaso"] },
];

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
  return tema.desde === tema.hasta ? `p. ${tema.desde}` : `pp. ${tema.desde}–${tema.hasta}`;
}
