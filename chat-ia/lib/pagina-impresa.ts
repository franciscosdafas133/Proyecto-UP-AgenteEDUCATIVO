// Convierte números de página del PDF del manual 2027-0 a la página impresa en la hoja.
// Por dentro todo sigue con la página del PDF; se convierte una sola vez, al mostrar o copiar.
import curso from "./curso.json";

export function paginaImpresa(paginaPdf: number): number | null {
  return Number.isInteger(paginaPdf) && paginaPdf >= 5 && paginaPdf <= 156 ? paginaPdf - 4 : null;
}

// Bloques de código y citas textuales (comillas): nunca se tocan.
const PROTEGIDO = /```[\s\S]*?(?:```|$)|`[^`\n]+`|«[^«»\n]+»|“[^“”\n]+”|"[^"\n]+"|‘[^‘’\n]+’/g;
const COMILLAS_APERTURA = '"«“‘`';

// Los espacios los avanza `saltar`, no los patrones: así ninguno se vuelve lento con texto largo (ReDoS).
const ESPACIOS = " \t\u00a0";
const MARCADOR = /(?<![\p{L}\d_.])(?:pp?\.|p[aá]gs?\.|(?:p[aá]gs?|p[aá]ginas?)(?=[ \t\u00a0]))/giu;
const MARCADOR_AQUI = new RegExp(MARCADOR.source, "iuy");
const RANGO = /[–—-]|(?:al?|hasta)(?!\p{L})/iuy;
const LISTA = /[,/]|[yeou](?!\p{L})/iuy;
const ARTICULO = /la(?!\p{L})/iuy;
const DIGITOS = /\d+/y;
const PALABRA = /\p{L}+/uy;
const NO_ES_PAGINA = /^(?:0|\d+(?:\.\d|[%°ºª]))/;

// Un año, u «(Vargas Llosa, p. 45)»: dos mayúsculas antes de la coma que no son del manual. Una sola no basta.
const ANIO_MANUAL = /\b(?:manual|material)[ \t\u00a0]20\d{2}/gi;
const ANIO = /(?<!\d)(?:1[5-9]|20)\d{2}[a-z]?(?!\d)/i;
const ANIO_FINAL = /(?<!\d)(?:1[5-9]|20)\d{2}[a-z]?\)?,?$/i;
const DEL_MANUAL = new RegExp(["manual", "material", "propedéutico", "tilde", ...curso.temas.map((t) => t.nombre.split(/[ :]/)[0])].join("|"), "i");
const DESPUES_AJENO = new RegExp(
  "^(?:del (?:libro|diccionario|art[ií]culo|ensayo|informe|archivo|documento|trabajo)|de la (?:novela|obra|revista|rae|RAE)"
  + "|de (?:tu|su|mi|ese|esa|este|esta|otro|otra) (?:libro|diccionario|art[ií]culo|ensayo|informe|archivo|documento|trabajo|texto|novela|obra|tesis))(?!\\p{L})"
  + "|^del texto de \\p{Lu}",
  "u",
);

// En vivo, una cita espera estos caracteres antes de mostrarse: lo que sigue puede cambiarla.
const ESPERA = 40;
const YA_DECIDE = /^(?:[);:\n]|\.\s)/;

function saltar(texto: string, pos: number): number {
  while (pos < texto.length && ESPACIOS.includes(texto[pos])) pos += 1;
  return pos;
}

/** Fin de lo que `patron` (sticky) encuentra justo en `pos`, o -1. */
function tomar(patron: RegExp, texto: string, pos: number): number {
  patron.lastIndex = pos;
  return patron.test(texto) ? patron.lastIndex : -1;
}

/** El número cuenta cosas: le sigue un plural («10 ejercicios»). */
function cuenta(texto: string, pos: number): boolean {
  const desde = saltar(texto, pos);
  const hasta = tomar(PALABRA, texto, desde);
  return hasta - desde > 3 && texto[hasta - 1] === "s";
}

type Numero = { desde: number; hasta: number; rango: boolean };

/** Los números de una cita («15», «15–18», «15, 17 y p. 19») desde `pos`, y dónde termina. */
function leerNumeros(texto: string, pos: number, plural: boolean, enParentesis: boolean): { numeros: Numero[]; fin: number } {
  const numeros: Numero[] = [];
  let fin = pos;
  let rango = false;
  for (;;) {
    let desde = saltar(texto, pos);
    if (texto.startsWith("**", desde)) desde += 2;
    const hasta = tomar(DIGITOS, texto, desde);
    if (hasta < 0 || (numeros.length > 0 && !plural && cuenta(texto, hasta))) break;
    numeros.push({ desde, hasta, rango });
    fin = texto.startsWith("**", hasta) ? hasta + 2 : hasta;

    const enlace = saltar(texto, fin);
    pos = tomar(RANGO, texto, enlace);
    rango = pos >= 0;
    if (!rango) pos = tomar(LISTA, texto, enlace);
    if (pos < 0) break;
    pos = saltar(texto, pos);
    const trasArticulo = tomar(ARTICULO, texto, pos);
    if (trasArticulo >= 0) pos = saltar(texto, trasArticulo);
    const trasMarcador = tomar(MARCADOR_AQUI, texto, pos);
    if (trasMarcador >= 0) pos = trasMarcador;
    else if (texto[enlace] === "," && !plural && !enParentesis) break;
  }
  return { numeros, fin };
}

function esAjenoAntes(linea: string): boolean {
  const limpia = linea.replace(ANIO_MANUAL, "");
  const abre = limpia.lastIndexOf("(");
  if (abre > limpia.lastIndexOf(")")) {
    const dentro = limpia.slice(abre + 1);
    if (ANIO.test(dentro)) return true;
    const obra = dentro.slice(0, Math.max(0, dentro.indexOf(",")));
    if ((obra.match(/(?<!\p{L})\p{Lu}/gu) ?? []).length > 1 && !DEL_MANUAL.test(obra)) return true;
  }
  return ANIO_FINAL.test(limpia.trimEnd());
}

export function paginasImpresasEnTexto(texto: string, streaming = false): string {
  const ultimaLinea = streaming ? texto.lastIndexOf("\n") + 1 : texto.length;
  let comillaAbierta = false;
  let salida = "";
  let inicio = 0;

  for (const protegido of [...texto.matchAll(PROTEGIDO), null]) {
    const tramo = texto.slice(inicio, protegido?.index);
    let cursor = 0;
    let revisado = Math.max(0, ultimaLinea - inicio);
    for (const marcador of tramo.matchAll(MARCADOR)) {
      if (marcador.index < cursor) continue;
      const antes = texto.slice(Math.max(0, inicio + marcador.index - 200), inicio + marcador.index);
      const linea = antes.slice(antes.lastIndexOf("\n") + 1);
      const enParentesis = linea.lastIndexOf("(") > linea.lastIndexOf(")");
      const plural = /^pp|s\.?$/i.test(marcador[0]);
      const { numeros, fin } = leerNumeros(tramo, marcador.index + marcador[0].length, plural, enParentesis);
      if (!numeros.length) continue;

      const sigue = texto.slice(inicio + fin, inicio + fin + ESPERA + 1);
      for (; revisado < marcador.index; revisado += 1) comillaAbierta ||= COMILLAS_APERTURA.includes(tramo[revisado]);
      if (streaming && (comillaAbierta || (sigue.length <= ESPERA && !YA_DECIDE.test(sigue)))) {
        return salida + tramo.slice(cursor, marcador.index);
      }

      const impresas = numeros.map((n) =>
        NO_ES_PAGINA.test(tramo.slice(n.desde, n.hasta + 2)) ? null : paginaImpresa(Number(tramo.slice(n.desde, n.hasta))));
      const valida = impresas.every((n, i) => n !== null && !(numeros[i].rango && n < impresas[i - 1]!));
      if (valida && !esAjenoAntes(linea) && !DESPUES_AJENO.test(sigue.slice(saltar(sigue, 0)))) {
        numeros.forEach((n, i) => {
          salida += tramo.slice(cursor, n.desde) + impresas[i];
          cursor = n.hasta;
        });
      }
      salida += tramo.slice(cursor, fin);
      cursor = fin;
    }
    for (; revisado < tramo.length; revisado += 1) comillaAbierta ||= COMILLAS_APERTURA.includes(tramo[revisado]);
    salida += tramo.slice(cursor) + (protegido?.[0] ?? "");
    inicio += tramo.length + (protegido?.[0].length ?? 0);
  }
  return salida;
}
