// Convierte números de página del PDF del manual 2027-0 a la página impresa en la hoja.
// Por dentro todo sigue con la página del PDF; se convierte una sola vez, al mostrar o copiar.
import curso from "./curso.json";

export const DESFASE_PAGINA = 4;
export const MIN_PAGINA_PDF = 5;
export const MAX_PAGINA_PDF = 156;

export function paginaImpresa(paginaPdf: number): number | null {
  return Number.isInteger(paginaPdf) && paginaPdf >= MIN_PAGINA_PDF && paginaPdf <= MAX_PAGINA_PDF
    ? paginaPdf - DESFASE_PAGINA
    : null;
}

function normalizar(texto: string): string {
  return texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
}

const PREFIJOS_PROPIOS_MANUAL = Array.from(
  new Set([
    "manual",
    "material",
    "propedeutico",
    ...curso.temas.flatMap((t) => [
      normalizar(t.nombre),
      normalizar(t.nombre.split(":")[0]),
      normalizar(t.nombre.split("(")[0]),
      normalizar(t.bloque),
    ]),
  ]),
).filter(Boolean);

// Bloques de código y citas textuales (comillas): nunca se tocan.
const PROTEGIDO = /```[\s\S]*?(?:```|$)|`[^`\n]+`|«[^«»\n]+»|“[^“”\n]+”|"[^"\n]+"|‘[^‘’\n]+’/g;
const COMILLAS_APERTURA = new Set(['"', "«", "“", "‘", "`"]);

const MARCADOR = String.raw`(?:(?:pp?|p[aá]gs?)\.[ \t\u00a0]*|(?:p[aá]gs?|p[aá]ginas?)[ \t\u00a0]+)`;
const INICIO_CITA = new RegExp(`(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_.])(${MARCADOR})(\\*\\*)?(\\d+)`, "gi");
const MARCADOR_PLURAL = /^(?:pp\.|p[aá]gs\.?|p[aá]ginas)/i;
const MARCADOR_PAGINA_SINGULAR = /^p[aá]gina[ \t\u00a0]+$/i;

const RANGO = /([ \t\u00a0]*[–—-][ \t\u00a0]*|[ \t\u00a0]+al[ \t\u00a0]+|[ \t\u00a0]+a[ \t\u00a0]+(?:la[ \t\u00a0]+)?)(\*\*)?(\d+)/iy;
const LISTA_CON_MARCADOR = new RegExp(
  `((?:,[ \\t\\u00a0]*|[ \\t\\u00a0]+(?:y|e)[ \\t\\u00a0]+)${MARCADOR}|[ \\t\\u00a0]+(?:y|e)[ \\t\\u00a0]+la[ \\t\\u00a0]+)(\\*\\*)?(\\d+)`,
  "iy",
);
const LISTA_COMA = /(,[ \t\u00a0]+)(\*\*)?(\d+)/y;
const LISTA_Y = /([ \t\u00a0]+(?:y|e)[ \t\u00a0]+)(\*\*)?(\d+)/iy;
const SIGUIENTE_INVALIDO = /^(?:\.\d|[%°ºª])/;

const ANIO_MANUAL_GLOBAL = /\b(?:manual|material)[ \t\u00a0]+20\d{2}(?:-\d)?\b/gi;
const ANIO_MANUAL_FINAL = /\b(?:manual|material)[ \t\u00a0]+20\d{2}(?:-\d)?$/i;
const ANIO_EN_PAREN = /(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?(?:[^\d]|$)/;
const ANIO_FINAL = /(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?\)?$/i;
const EMPIEZA_MAYUSCULA = /^[A-ZÁÉÍÓÚÜÑ]/;

const SUSTANTIVOS_DEL = ["libro", "diccionario", "artículo", "articulo", "ensayo", "informe", "archivo", "documento", "trabajo"];
const SUSTANTIVOS_DE_LA = ["novela", "obra", "revista", "rae"];
const POSESIVOS = ["tu", "su", "mi", "ese", "esa", "este", "esta", "otro", "otra"];
const SUSTANTIVOS_POS = [...SUSTANTIVOS_DEL, "texto", "novela", "obra", "tesis"];
const DESPUES_AJENO = new RegExp(
  `^[ \\t\\u00a0]+de(?:l[ \\t\\u00a0]+(?:${SUSTANTIVOS_DEL.join("|")})|[ \\t\\u00a0]+(?:la[ \\t\\u00a0]+(?:${SUSTANTIVOS_DE_LA.join("|")})|(?:${POSESIVOS.join("|")})[ \\t\\u00a0]+(?:${SUSTANTIVOS_POS.join("|")})))\\b`,
  "i",
);

const MARCADORES_LISTA = [
  "p.", "pp.", "pag.", "pág.", "pags.", "págs.", "pag ", "pág ", "pags ", "págs ", "página ", "pagina ", "páginas ", "paginas ",
];

function esPrefijoDe(valor: string, opciones: readonly string[]): boolean {
  return opciones.some((op) => op.startsWith(valor));
}

function esPropioDelManual(antesComa: string): boolean {
  const norm = normalizar(antesComa);
  return PREFIJOS_PROPIOS_MANUAL.some(
    (prefijo) =>
      norm === prefijo ||
      norm.startsWith(`${prefijo} `) ||
      norm.startsWith(`${prefijo}:`) ||
      norm.startsWith(`${prefijo},`),
  );
}

function esAjenoAntes(texto: string, inicioGlobal: number, lineaInicio: number, iParen: number): boolean {
  if (iParen >= 0) {
    const inicioDentro = iParen + 1;
    const largo = inicioGlobal - inicioDentro;
    const cabeza = texto.slice(inicioDentro, Math.min(inicioGlobal, inicioDentro + 160)).trimStart();
    const cola = largo > 160 ? texto.slice(inicioGlobal - 80, inicioGlobal).trimEnd() : cabeza.trimEnd();
    if (cabeza) {
      const sinAnioManual = (largo <= 160 ? cola : `${cabeza} ${cola}`).replace(ANIO_MANUAL_GLOBAL, "");
      if (ANIO_EN_PAREN.test(sinAnioManual)) return true;
      if (cola.endsWith(",")) {
        const antesComa = (largo <= 160 ? cola.slice(0, -1) : cabeza).trim();
        if (EMPIEZA_MAYUSCULA.test(antesComa) && !esPropioDelManual(antesComa)) return true;
      }
    }
  }
  const antes = texto.slice(Math.max(lineaInicio, inicioGlobal - 80), inicioGlobal).trimEnd().replace(/,$/, "").trimEnd();
  return ANIO_FINAL.test(antes) && !ANIO_MANUAL_FINAL.test(antes);
}

function esPrefijoMarcador(valor: string): boolean {
  if (valor === "" || valor === "*" || valor === "**") return true;
  if (valor.endsWith("*")) {
    const sinAst = valor.endsWith("**") ? valor.slice(0, -2) : valor.slice(0, -1);
    const limpio = sinAst.trimEnd();
    return MARCADORES_LISTA.some((m) => m.trimEnd() === limpio);
  }
  const limpio = valor.replace(/[ \t\u00a0]+/g, " ");
  return esPrefijoDe(limpio, MARCADORES_LISTA) || MARCADORES_LISTA.some((m) => limpio === `${m.trimEnd()} `);
}

function puedeCambiarDespues(cola: string, puedeRango: boolean, aceptaComaLibre: boolean): boolean {
  if (cola === "" || cola === ".") return true;

  const mAjeno = DESPUES_AJENO.exec(cola);
  if (mAjeno) return mAjeno[0].length === cola.length;

  const primer = cola[0];
  if (primer === ",") {
    const resto = cola.slice(1).trimStart().toLowerCase();
    if (aceptaComaLibre && (resto === "" || resto === "*" || resto === "**")) return true;
    return esPrefijoMarcador(resto);
  }
  if (primer === "–" || primer === "—" || primer === "-") {
    if (!puedeRango) return false;
    const resto = cola.slice(1).trimStart();
    return resto === "" || resto === "*" || resto === "**";
  }
  if (primer !== " " && primer !== "\t" && primer !== "\u00a0") return false;

  const norm = cola.slice(1).replace(/[ \t\u00a0]+/g, " ").toLowerCase();
  const s = norm.trimStart();
  if (s === "") return true;

  // Rango con guion tras espacio.
  if (puedeRango && /^[–—-]/.test(s)) {
    const resto = s.slice(1).trimStart();
    return resto === "" || resto === "*" || resto === "**";
  }

  const palabras = s.split(" ");
  const [w0, w1, w2] = palabras;

  // Prefijo de «del libro», «de la novela», «de tu ensayo».
  if (palabras.length === 1 && (w0 === "d" || w0 === "de" || w0 === "del")) return true;
  if (palabras.length === 2 && w0 === "del" && esPrefijoDe(w1, SUSTANTIVOS_DEL)) return true;
  if (palabras.length === 2 && w0 === "de" && (esPrefijoDe(w1, ["la"]) || esPrefijoDe(w1, POSESIVOS))) return true;
  if (palabras.length === 3 && w0 === "de" && w1 === "la" && esPrefijoDe(w2, SUSTANTIVOS_DE_LA)) return true;
  if (palabras.length === 3 && w0 === "de" && POSESIVOS.includes(w1) && esPrefijoDe(w2, SUSTANTIVOS_POS)) return true;

  // Prefijo de rango con «a», «al», «a la».
  if (puedeRango) {
    if (palabras.length === 1 && (w0 === "a" || w0 === "al")) return true;
    if (palabras.length === 2 && w0 === "al" && (w1 === "" || w1 === "*" || w1 === "**")) return true;
    if (palabras.length === 2 && w0 === "a" && (w1 === "" || w1 === "*" || w1 === "**" || "la".startsWith(w1))) return true;
    if (palabras.length === 3 && w0 === "a" && w1 === "la" && (w2 === "" || w2 === "*" || w2 === "**")) return true;
  }

  // Prefijo de lista con «y» / «e».
  if (w0 === "y" || w0 === "e") {
    if (palabras.length === 1) return true;
    const trasY = s.slice(2);
    if (trasY === "" || trasY === "*" || trasY === "**") return true;
    if (palabras.length === 2 && "la".startsWith(w1)) return true;
    if (palabras.length === 3 && w1 === "la" && (w2 === "" || w2 === "*" || w2 === "**")) return true;
    if (esPrefijoMarcador(trasY)) return true;
  }

  return false;
}

type ItemCita = { sep: string; abre: string; raw: string; cierre: string; finDigitos: number; rango: boolean };

function convertirSegmento(
  segmento: string,
  texto: string,
  offset: number,
  streaming: boolean,
  comillaAbiertaPos: number,
  estadoLinea: { scanPos: number; lineaInicio: number; iParen: number },
): { texto: string; cortado: boolean } {
  INICIO_CITA.lastIndex = 0;
  const partes: string[] = [];
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = INICIO_CITA.exec(segmento)) !== null) {
    const inicio = match.index;
    const inicioGlobal = offset + inicio;

    for (let j = estadoLinea.scanPos; j < inicioGlobal; j += 1) {
      const ch = texto.charCodeAt(j);
      if (ch === 10) {
        estadoLinea.lineaInicio = j + 1;
        estadoLinea.iParen = -1;
      } else if (ch === 40) {
        estadoLinea.iParen = j;
      } else if (ch === 41) {
        estadoLinea.iParen = -1;
      }
    }
    estadoLinea.scanPos = inicioGlobal;

    const enParen = estadoLinea.iParen >= 0;
    const plural = MARCADOR_PLURAL.test(match[1]);
    const aceptaComaLibre = enParen || plural;
    const aceptaYLibre = enParen || !MARCADOR_PAGINA_SINGULAR.test(match[1]);

    const items: ItemCita[] = [];
    let pos = inicio + match[0].length;
    const abre0 = match[2] ?? "";
    const finDig0 = pos;
    let cierre0 = "";
    let negritaSinCerrar = false;
    if (abre0) {
      if (segmento.startsWith("**", pos)) {
        cierre0 = "**";
        pos += 2;
      } else {
        negritaSinCerrar = true;
      }
    }
    items.push({ sep: match[1], abre: abre0, raw: match[3], cierre: cierre0, finDigitos: finDig0, rango: false });

    while (!negritaSinCerrar && pos < segmento.length) {
      let m: RegExpExecArray | null = null;
      let esRango = false;
      if (!items[items.length - 1].rango) {
        RANGO.lastIndex = pos;
        m = RANGO.exec(segmento);
        esRango = Boolean(m);
      }
      if (!m) {
        LISTA_CON_MARCADOR.lastIndex = pos;
        m = LISTA_CON_MARCADOR.exec(segmento);
      }
      if (!m && aceptaComaLibre) {
        LISTA_COMA.lastIndex = pos;
        m = LISTA_COMA.exec(segmento);
      }
      if (!m && aceptaYLibre) {
        LISTA_Y.lastIndex = pos;
        m = LISTA_Y.exec(segmento);
      }
      if (!m) break;
      const abre = m[2] ?? "";
      pos = m.index + m[0].length;
      const finDig = pos;
      let cierre = "";
      if (abre) {
        if (segmento.startsWith("**", pos)) {
          cierre = "**";
          pos += 2;
        } else {
          negritaSinCerrar = true;
        }
      }
      items.push({ sep: m[1], abre, raw: m[3], cierre, finDigitos: finDig, rango: esRango });
    }

    INICIO_CITA.lastIndex = pos;
    partes.push(segmento.slice(cursor, inicio));
    cursor = pos;

    const finGlobal = offset + pos;
    const enComillaAbierta = streaming && comillaAbiertaPos >= 0 && inicioGlobal > comillaAbiertaPos;
    const ajenoAntes = esAjenoAntes(texto, inicioGlobal, estadoLinea.lineaInicio, estadoLinea.iParen);

    if (streaming) {
      if (enComillaAbierta) {
        return { texto: partes.join(""), cortado: true };
      }
      if (!ajenoAntes) {
        const restantes = texto.length - finGlobal;
        if (negritaSinCerrar && restantes <= 1) {
          return { texto: partes.join(""), cortado: true };
        }
        if (restantes <= 40 && puedeCambiarDespues(texto.slice(finGlobal), !items[items.length - 1].rango, aceptaComaLibre)) {
          return { texto: partes.join(""), cortado: true };
        }
      }
    }

    const original = segmento.slice(inicio, pos);
    if (ajenoAntes || DESPUES_AJENO.test(texto.slice(finGlobal, finGlobal + 40))) {
      partes.push(original);
      continue;
    }

    const convertidos: number[] = [];
    for (let i = 0; i < items.length; i += 1) {
      const item = items[i];
      const impresa =
        !item.raw.startsWith("0") && !SIGUIENTE_INVALIDO.test(texto.slice(offset + item.finDigitos, offset + item.finDigitos + 2))
          ? paginaImpresa(Number(item.raw))
          : null;
      if (impresa === null || (item.rango && impresa < convertidos[i - 1])) break;
      convertidos.push(impresa);
    }

    if (convertidos.length < items.length) {
      partes.push(original);
      continue;
    }

    for (let i = 0; i < items.length; i += 1) {
      const item = items[i];
      partes.push(item.sep, item.abre, String(convertidos[i]), item.cierre);
    }
  }

  partes.push(segmento.slice(cursor));
  return { texto: partes.join(""), cortado: false };
}

export function paginasImpresasEnTexto(texto: string, streaming = false): string {
  if (!texto) return texto;
  const ultimaLineaInicio = streaming ? texto.lastIndexOf("\n") + 1 : texto.length;
  let comillaAbiertaPos = -1;
  const estadoLinea = { scanPos: 0, lineaInicio: 0, iParen: -1 };
  const partes: string[] = [];
  let cursor = 0;

  const procesarTramo = (desde: number, hasta: number): boolean => {
    if (hasta <= desde) return false;
    if (streaming && comillaAbiertaPos < 0 && hasta > ultimaLineaInicio) {
      for (let i = Math.max(desde, ultimaLineaInicio); i < hasta; i += 1) {
        if (COMILLAS_APERTURA.has(texto[i])) {
          comillaAbiertaPos = i;
          break;
        }
      }
    }
    const res = convertirSegmento(texto.slice(desde, hasta), texto, desde, streaming, comillaAbiertaPos, estadoLinea);
    partes.push(res.texto);
    return res.cortado;
  };

  for (const m of texto.matchAll(PROTEGIDO)) {
    const inicio = m.index!;
    if (procesarTramo(cursor, inicio)) return partes.join("");
    partes.push(m[0]);
    cursor = inicio + m[0].length;
  }
  procesarTramo(cursor, texto.length);
  return partes.join("");
}
