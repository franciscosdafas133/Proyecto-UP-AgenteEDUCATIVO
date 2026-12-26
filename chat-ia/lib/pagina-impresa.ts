// Convierte números de página del PDF del manual 2027-0 a la página impresa en la hoja.
// Por dentro todo sigue con la página del PDF; se convierte una sola vez, al mostrar o copiar.

export const DESFASE_PAGINA = 4;
export const MIN_PAGINA_PDF = 5;
export const MAX_PAGINA_PDF = 156;
export const MIN_PAGINA_IMPRESA = 1;
export const MAX_PAGINA_IMPRESA = MAX_PAGINA_PDF - DESFASE_PAGINA;

export function paginaImpresa(paginaPdf: number): number | null {
  if (!Number.isInteger(paginaPdf) || paginaPdf < MIN_PAGINA_PDF || paginaPdf > MAX_PAGINA_PDF) {
    return null;
  }
  return paginaPdf - DESFASE_PAGINA;
}

// Bloques de código y citas textuales (comillas): nunca se tocan.
const PROTEGIDO = /```[\s\S]*?(?:```|$)|`[^`\n]+`|«[^«»\n]+»|“[^“”\n]+”|"[^"\n]+"|‘[^‘’\n]+’/g;
const PROTEGIDO_STREAM = /```[\s\S]*?(?:```|$)|`[^`\n]*(?:`|$)|«[^«»\n]*(?:»|$)|“[^“”\n]*(?:”|$)|"[^"\n]*(?:"|$)|‘[^‘’\n]*(?:’|$)/g;

const INICIO_CITA = /(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_.])((?:pp?|p[aá]gs?)\.[ \t\u00a0]*|p[aá]ginas?[ \t\u00a0]+)(\d+)/gi;
const MARCADOR_PLURAL = /^(?:pp\.|p[aá]gs\.|p[aá]ginas)/i;
const RANGO = /^(?:([ \t\u00a0]*[–—-][ \t\u00a0]*)|([ \t\u00a0]+a(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+))(\d+)/i;
const LISTA_CON_MARCADOR = /^((?:,[ \t\u00a0]*|[ \t\u00a0]+(?:y|e)[ \t\u00a0]+)(?:(?:pp?|p[aá]gs?)\.[ \t\u00a0]*|p[aá]ginas?[ \t\u00a0]+))(\d+)/i;
const LISTA_COMA = /^(,[ \t\u00a0]+)(\d+)/;
const LISTA_Y = /^([ \t\u00a0]+(?:y|e)[ \t\u00a0]+(?:la[ \t\u00a0]+)?)(\d+)/i;

const PREFIJO_MANUAL_EN_PAREN = /^(?:(?:en\s+)?(?:el\s+)?manual(?:\s+\d{4}(?:-\d)?)?|(?:el\s+)?material(?:\s+del\s+curso)?|proped[eé]utico(?:\s+en\s+lenguaje)?|teor[ií]a|ejercicios?|anexo|lecturas?|por\s+ejemplo|p\.\s*ej\.|ej\.|v[eé]ase|ver|cf\.?|cfr\.?|es\s+decir|o\s+sea|as[ií]|aqu[ií]|tambi[eé]n|adem[aá]s|luego|despu[eé]s|antes)\s*,$/i;
const ANIO_EN_PAREN = /(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?(?:[^\d]|$)/;
const PREFIJO_BIBLIO_CERCANO = /(?:(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?\s*\)?|\bs\.\s*f\.|\b(?:ib[ií]d|op\.\s*cit|loc\.\s*cit)\.?|\b(?:vol|tomo|cap|ed)\.\s*\d+|\b(?:la\s+RAE|Real\s+Academia(?:\s+Espa[nñ]ola)?|el\s+diccionario|el\s+DLE|el\s+DPD|la\s+NGLE|la\s+OLE|(?:tu|su|mi|ese|esa|otro|otra)\s+(?:texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|libro|novela|obra|art[ií]culo|informe|tesis)|la\s+novela|el\s+libro|el\s+art[ií]culo|la\s+revista)(?:\s*\(\s*\d{4}[a-z]?\s*\))?)[ \t\u00a0]*,?[ \t\u00a0]*$/i;
const DESPUES_AJENO = /^[ \t\u00a0]+(?:de(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+(?:libro|diccionario|novela|obra|ensayo|art[ií]culo|revista|tesis|informe|archivo|documento|pdf|trabajo|cuaderno|rae|real\s+academia|dle|dpd|ngle|ole)|de[ \t\u00a0]+(?:tu|su|mi|ese|esa|este|esta|otro|otra)[ \t\u00a0]+(?:libro|texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|novela|obra|informe|tesis|art[ií]culo))\b/i;

type ItemPagina = {
  sep: string;
  raw: string;
  start: number;
  end: number;
  esFinRango: boolean;
};

function parentesisAbierto(texto: string, pos: number): number {
  const linea = texto.lastIndexOf("\n", pos - 1);
  for (let i = pos - 1; i > linea; i -= 1) {
    const ch = texto[i];
    if (ch === ")") return -1;
    if (ch === "(") return i;
  }
  return -1;
}

function esReferenciaAjena(texto: string, inicio: number, fin: number, abierto: number): boolean {
  if (abierto !== -1) {
    const dentroAntes = texto.slice(abierto + 1, inicio).trim();
    if (dentroAntes) {
      if (dentroAntes.endsWith(",")) {
        if (!PREFIJO_MANUAL_EN_PAREN.test(dentroAntes)) return true;
      } else if (ANIO_EN_PAREN.test(dentroAntes)) {
        return true;
      }
    }
  }
  const lineaInicio = Math.max(0, texto.lastIndexOf("\n", inicio - 1) + 1, inicio - 120);
  const antes = texto.slice(lineaInicio, inicio);
  if (PREFIJO_BIBLIO_CERCANO.test(antes)) return true;
  if (DESPUES_AJENO.test(texto.slice(fin, fin + 60))) return true;
  return false;
}

function numeroValidoDespues(texto: string, fin: number): boolean {
  const siguiente = texto.slice(fin, fin + 3);
  if (/^\.\d/.test(siguiente)) return false;
  if (/^[%°ºª]/.test(siguiente)) return false;
  return true;
}

function convertirSegmento(
  segmento: string,
  textoCompleto: string,
  offset: number,
  streaming: boolean,
): string {
  INICIO_CITA.lastIndex = 0;
  let salida = "";
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = INICIO_CITA.exec(segmento)) !== null) {
    const inicioLocal = match.index;
    const inicioGlobal = offset + inicioLocal;
    const marcador = match[1];
    const plural = MARCADOR_PLURAL.test(marcador);
    const abierto = parentesisAbierto(textoCompleto, inicioGlobal);
    const enParentesis = abierto !== -1;

    const items: ItemPagina[] = [{
      sep: marcador,
      raw: match[2],
      start: inicioLocal + marcador.length,
      end: inicioLocal + match[0].length,
      esFinRango: false,
    }];

    let pos = inicioLocal + match[0].length;
    while (pos < segmento.length) {
      const resto = segmento.slice(pos);
      const ultimo = items[items.length - 1];

      if (!ultimo.esFinRango) {
        const mr = RANGO.exec(resto);
        if (mr) {
          const sep = mr[1] ?? mr[2];
          items.push({ sep, raw: mr[3], start: pos + sep.length, end: pos + mr[0].length, esFinRango: true });
          pos += mr[0].length;
          continue;
        }
      }

      const mlm = LISTA_CON_MARCADOR.exec(resto);
      if (mlm) {
        items.push({ sep: mlm[1], raw: mlm[2], start: pos + mlm[1].length, end: pos + mlm[0].length, esFinRango: false });
        pos += mlm[0].length;
        continue;
      }

      const mlc = LISTA_COMA.exec(resto);
      if (mlc && (enParentesis || plural)) {
        items.push({ sep: mlc[1], raw: mlc[2], start: pos + mlc[1].length, end: pos + mlc[0].length, esFinRango: false });
        pos += mlc[0].length;
        continue;
      }

      const mly = LISTA_Y.exec(resto);
      if (mly && (enParentesis || plural || /\bla\b/i.test(mly[1]))) {
        items.push({ sep: mly[1], raw: mly[2], start: pos + mly[1].length, end: pos + mly[0].length, esFinRango: false });
        pos += mly[0].length;
        continue;
      }

      break;
    }

    const finLocal = pos;
    const finGlobal = offset + finLocal;
    INICIO_CITA.lastIndex = finLocal;

    salida += segmento.slice(cursor, inicioLocal);
    cursor = finLocal;

    if (esReferenciaAjena(textoCompleto, inicioGlobal, finGlobal, abierto)) {
      salida += segmento.slice(inicioLocal, finLocal);
      continue;
    }

    const ultimoIncompleto = streaming && finGlobal === textoCompleto.length;
    const completos = ultimoIncompleto ? items.slice(0, -1) : items;

    let todosValidos = true;
    const convertidos: number[] = [];
    for (let i = 0; i < completos.length; i += 1) {
      const item = completos[i];
      if (item.raw.startsWith("0") || !numeroValidoDespues(textoCompleto, offset + item.end)) {
        todosValidos = false;
        break;
      }
      const n = Number(item.raw);
      const impresa = paginaImpresa(n);
      if (impresa === null) {
        todosValidos = false;
        break;
      }
      if (item.esFinRango && impresa < convertidos[i - 1]) {
        todosValidos = false;
        break;
      }
      convertidos.push(impresa);
    }

    if (!todosValidos) {
      salida += segmento.slice(inicioLocal, finLocal);
      continue;
    }

    for (let i = 0; i < completos.length; i += 1) {
      salida += completos[i].sep + String(convertidos[i]);
    }
    if (ultimoIncompleto) {
      // Mientras llega el número final, se retienen los dígitos para no mostrar un número que luego cambia.
      salida += items[items.length - 1].sep;
    }
  }

  salida += segmento.slice(cursor);
  return salida;
}

export function paginasImpresasEnTexto(texto: string, streaming = false): string {
  if (!texto) return texto;
  const patron = streaming ? PROTEGIDO_STREAM : PROTEGIDO;
  patron.lastIndex = 0;
  let salida = "";
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = patron.exec(texto)) !== null) {
    if (match.index > cursor) {
      salida += convertirSegmento(texto.slice(cursor, match.index), texto, cursor, streaming);
    }
    salida += match[0];
    cursor = match.index + match[0].length;
  }
  if (cursor < texto.length) {
    salida += convertirSegmento(texto.slice(cursor), texto, cursor, streaming);
  }
  return salida;
}
