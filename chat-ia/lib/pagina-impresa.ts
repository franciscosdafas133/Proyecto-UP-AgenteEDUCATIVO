// Convierte números de página del PDF del manual 2027-0 a la página impresa en la hoja.
// Por dentro todo sigue con la página del PDF; se convierte una sola vez, al mostrar o copiar.

export const DESFASE_PAGINA = 4;
export const MIN_PAGINA_PDF = 5;
export const MAX_PAGINA_PDF = 156;

export function paginaImpresa(paginaPdf: number): number | null {
  return Number.isInteger(paginaPdf) && paginaPdf >= MIN_PAGINA_PDF && paginaPdf <= MAX_PAGINA_PDF
    ? paginaPdf - DESFASE_PAGINA
    : null;
}

// Bloques de código y citas textuales (comillas): nunca se tocan.
const PROTEGIDO = /```[\s\S]*?(?:```|$)|`[^`\n]+`|«[^«»\n]+»|“[^“”\n]+”|"[^"\n]+"|‘[^‘’\n]+’/g;
const PROTEGIDO_STREAM = /```[\s\S]*?(?:```|$)|`[^`\n]*(?:`|$)|«[^«»\n]*(?:»|$)|“[^“”\n]*(?:”|$)|"[^"\n]*(?:"|$)|‘[^‘’\n]*(?:’|$)/g;

const MARCADOR = String.raw`(?:pp?|p[aá]gs?)\.[ \t\u00a0]*|p[aá]ginas?[ \t\u00a0]+`;
const INICIO_CITA = new RegExp(`(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_.])(${MARCADOR})(\\d+)`, "gi");
const MARCADOR_PLURAL = /^(?:pp\.|p[aá]gs\.|p[aá]ginas)/i;
const RANGO = /^([ \t\u00a0]*[–—-][ \t\u00a0]*|[ \t\u00a0]+a(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+)(\d+)/i;
const LISTA_CON_MARCADOR = new RegExp(
  `^((?:,[ \\t\\u00a0]*|[ \\t\\u00a0]+(?:y|e)[ \\t\\u00a0]+)(?:${MARCADOR})|[ \\t\\u00a0]+(?:y|e)[ \\t\\u00a0]+la[ \\t\\u00a0]+)(\\d+)`,
  "i",
);
const LISTA_SIMPLE = /^(,[ \t\u00a0]+|[ \t\u00a0]+(?:y|e)[ \t\u00a0]+)(\d+)/i;
const SIGUIENTE_INVALIDO = /^(?:\.\d|[%°ºª])/;

const PREFIJO_MANUAL_EN_PAREN = /^(?:(?:en\s+)?(?:el\s+)?manual(?:\s+\d{4}(?:-\d)?)?|(?:el\s+)?material(?:\s+del\s+curso)?|proped[eé]utico(?:\s+en\s+lenguaje)?|teor[ií]a|ejercicios?|anexo|lecturas?|por\s+ejemplo|p\.\s*ej\.|ej\.|v[eé]ase|ver|cf\.?|cfr\.?|es\s+decir|o\s+sea|as[ií]|aqu[ií]|tambi[eé]n|adem[aá]s|luego|despu[eé]s|antes)\s*,$/i;
const ANIO_EN_PAREN = /(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?(?:[^\d]|$)/;
const PREFIJO_BIBLIO_CERCANO = /(?:(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?\s*\)?|\bs\.\s*f\.|\b(?:ib[ií]d|op\.\s*cit|loc\.\s*cit)\.?|\b(?:vol|tomo|cap|ed)\.\s*\d+|\b(?:la\s+RAE|Real\s+Academia(?:\s+Espa[nñ]ola)?|el\s+diccionario|el\s+DLE|el\s+DPD|la\s+NGLE|la\s+OLE|(?:tu|su|mi|ese|esa|otro|otra)\s+(?:texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|libro|novela|obra|art[ií]culo|informe|tesis)|la\s+novela|el\s+libro|el\s+art[ií]culo|la\s+revista)(?:\s*\(\s*\d{4}[a-z]?\s*\))?)[ \t\u00a0]*,?[ \t\u00a0]*$/i;
const DESPUES_AJENO = /^[ \t\u00a0]+(?:de(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+(?:libro|diccionario|novela|obra|ensayo|art[ií]culo|revista|tesis|informe|archivo|documento|pdf|trabajo|cuaderno|rae|real\s+academia|dle|dpd|ngle|ole)|de[ \t\u00a0]+(?:tu|su|mi|ese|esa|este|esta|otro|otra)[ \t\u00a0]+(?:libro|texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|novela|obra|informe|tesis|art[ií]culo))\b/i;

function esReferenciaAjena(texto: string, fin: number, antesLinea: string, enParen: boolean, iParen: number): boolean {
  if (enParen) {
    const dentro = antesLinea.slice(iParen + 1).trim();
    if (dentro && (dentro.endsWith(",") ? !PREFIJO_MANUAL_EN_PAREN.test(dentro) : ANIO_EN_PAREN.test(dentro))) {
      return true;
    }
  }
  return PREFIJO_BIBLIO_CERCANO.test(antesLinea.slice(-120)) || DESPUES_AJENO.test(texto.slice(fin, fin + 60));
}

function convertirSegmento(segmento: string, texto: string, offset: number, streaming: boolean): string {
  INICIO_CITA.lastIndex = 0;
  let salida = "";
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = INICIO_CITA.exec(segmento)) !== null) {
    const inicio = match.index;
    const inicioGlobal = offset + inicio;
    const lineaInicio = inicioGlobal ? texto.lastIndexOf("\n", inicioGlobal - 1) + 1 : 0;
    const antesLinea = texto.slice(lineaInicio, inicioGlobal);
    const iParen = antesLinea.lastIndexOf("(");
    const enParen = iParen >= 0 && !antesLinea.includes(")", iParen);
    const listaLibre = enParen || MARCADOR_PLURAL.test(match[1]);

    const items = [{ sep: match[1], raw: match[2], fin: inicio + match[0].length, rango: false }];
    let pos = items[0].fin;
    while (pos < segmento.length) {
      const resto = segmento.slice(pos);
      const mr = !items[items.length - 1].rango ? RANGO.exec(resto) : null;
      const m = mr || LISTA_CON_MARCADOR.exec(resto) || (listaLibre ? LISTA_SIMPLE.exec(resto) : null);
      if (!m) break;
      pos += m[0].length;
      items.push({ sep: m[1], raw: m[2], fin: pos, rango: Boolean(mr) });
    }

    INICIO_CITA.lastIndex = pos;
    salida += segmento.slice(cursor, inicio);
    cursor = pos;

    const original = segmento.slice(inicio, pos);
    const finGlobal = offset + pos;
    if (esReferenciaAjena(texto, finGlobal, antesLinea, enParen, iParen)) {
      salida += original;
      continue;
    }

    const incompleto = streaming && finGlobal === texto.length;
    const completos = incompleto ? items.slice(0, -1) : items;
    const convertidos: number[] = [];
    for (let i = 0; i < completos.length; i += 1) {
      const item = completos[i];
      const impresa = !item.raw.startsWith("0") && !SIGUIENTE_INVALIDO.test(texto.slice(offset + item.fin, offset + item.fin + 2))
        ? paginaImpresa(Number(item.raw))
        : null;
      if (impresa === null || (item.rango && impresa < convertidos[i - 1])) break;
      convertidos.push(impresa);
    }

    if (convertidos.length < completos.length) {
      salida += original;
      continue;
    }

    salida += completos.map((item, i) => item.sep + convertidos[i]).join("");
    if (incompleto) salida += items[items.length - 1].sep;
  }

  return salida + segmento.slice(cursor);
}

export function paginasImpresasEnTexto(texto: string, streaming = false): string {
  if (!texto) return texto;
  let salida = "";
  let cursor = 0;
  for (const m of texto.matchAll(streaming ? PROTEGIDO_STREAM : PROTEGIDO)) {
    const inicio = m.index!;
    if (inicio > cursor) salida += convertirSegmento(texto.slice(cursor, inicio), texto, cursor, streaming);
    salida += m[0];
    cursor = inicio + m[0].length;
  }
  return cursor < texto.length ? salida + convertirSegmento(texto.slice(cursor), texto, cursor, streaming) : salida;
}
