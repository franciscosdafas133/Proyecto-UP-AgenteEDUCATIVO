import type { ItemQuiz } from "./quiz-practico";

export type Sujeto =
  | { tipo: "tramo"; inicio: number; fin: number }
  | { tipo: "tacito" }
  | { tipo: "unimembre" };

export type GrupoMarcado = {
  inicio: number;
  fin: number;
  sigla: string;
};

export type EstadoGrupo = "bien" | "medias" | "mal" | "no-pedido";

/** Mismo orden que `SIGLAS` en el banco para no dar pistas según la pregunta. */
export const SIGLAS_SINTAXIS = [
  "N", "NS", "NP", "MD", "MI", "Ap.", "OD", "OI", "C", "PS", "PO",
  "A", "MP", "M.Imp.", "MD (Ap.)", "MI (c.c.)",
] as const;

export const NOMBRES_SIGLAS: Record<string, string> = {
  N: "núcleo",
  NS: "núcleo del sujeto",
  NP: "núcleo del predicado",
  MD: "modificador directo",
  MI: "modificador indirecto",
  "Ap.": "aposición",
  OD: "objeto directo",
  OI: "objeto indirecto",
  C: "circunstancia",
  PS: "predicativo subjetivo",
  PO: "predicativo objetivo",
  A: "agente",
  MP: "marca de pasiva",
  "M.Imp.": "marca de verbo impersonal",
  "MD (Ap.)": "modificador directo (aposición)",
  "MI (c.c.)": "modificador indirecto (construcción comparativa)",
};

export function palabrasDeOracion(texto: string): string[] {
  const limpio = texto.trim();
  return limpio ? limpio.split(/\s+/) : [];
}

export function siglasDeItem(item: ItemQuiz): string[] {
  const opciones = item.campos.find((c) => /^\d+$/.test(c.id))?.opciones;
  return opciones && opciones.length > 0 ? opciones : [...SIGLAS_SINTAXIS];
}

export function etiquetaSigla(sigla: string): string {
  const nombre = NOMBRES_SIGLAS[sigla];
  return nombre ? `${sigla} · ${nombre}` : sigla;
}

/** True si el intento empezó en la pantalla por palabra: la nueva guarda `grupos` junto con el límite, la de antes no. */
export function esRespuestaAntigua(valores: Record<string, string>): boolean {
  return !("grupos" in valores)
    && Object.entries(valores).some(([k, v]) => /^(\d+|limite)$/.test(k) && v.trim() !== "");
}

export function sujetoALimites(
  sujeto: Sujeto | null,
  totalPalabras: number,
): { limite: string; limite2: string } | null {
  if (!sujeto) return { limite: "", limite2: "" };
  if (sujeto.tipo === "tacito") return { limite: "ST/P", limite2: "" };
  if (sujeto.tipo === "unimembre") return { limite: "OU – P", limite2: "" };
  const inicio = Math.min(sujeto.inicio, sujeto.fin);
  const fin = Math.max(sujeto.inicio, sujeto.fin);
  if (!Number.isInteger(inicio) || !Number.isInteger(fin) || inicio < 0 || fin >= totalPalabras) return null;
  if (inicio === 0 && fin === totalPalabras - 1) return null;
  if (inicio === 0) return { limite: `${fin + 1} S/P`, limite2: "" };
  if (fin === totalPalabras - 1) return { limite: `${inicio} P/S`, limite2: "" };
  return { limite: `${inicio} P/S`, limite2: `${fin + 1} S/P` };
}

export function limitesASujeto(
  limite: string | undefined,
  limite2: string | undefined,
  totalPalabras: number,
): Sujeto | null {
  const lim = (limite ?? "").trim();
  if (!lim) return null;
  if (lim === "ST/P") return { tipo: "tacito" };
  if (lim === "OU – P") return { tipo: "unimembre" };
  const corte = lim.match(/^(\d+) (S\/P|P\/S)$/);
  if (!corte) return null;
  const pos = Number(corte[1]);
  if (!Number.isInteger(pos) || pos < 1 || pos >= totalPalabras) return null;
  if (corte[2] === "S/P") return { tipo: "tramo", inicio: 0, fin: pos - 1 };
  const corte2 = (limite2 ?? "").trim().match(/^(\d+) S\/P$/);
  if (corte2) {
    const pos2 = Number(corte2[1]);
    if (Number.isInteger(pos2) && pos2 > pos && pos2 < totalPalabras) {
      return { tipo: "tramo", inicio: pos, fin: pos2 - 1 };
    }
  }
  return { tipo: "tramo", inicio: pos, fin: totalPalabras - 1 };
}

export function cortesDeSujeto(sujeto: Sujeto | null, totalPalabras: number): number[] {
  if (!sujeto || sujeto.tipo !== "tramo") return [];
  const cortes: number[] = [];
  if (sujeto.inicio > 0) cortes.push(sujeto.inicio);
  if (sujeto.fin + 1 < totalPalabras) cortes.push(sujeto.fin + 1);
  return cortes;
}

export function enSujeto(indice: number, sujeto: Sujeto | null): boolean {
  return sujeto?.tipo === "tramo" && indice >= sujeto.inicio && indice <= sujeto.fin;
}

export function cruzaLimite(
  inicio: number,
  fin: number,
  sujeto: Sujeto | null,
  totalPalabras: number,
): boolean {
  const a = Math.min(inicio, fin);
  const b = Math.max(inicio, fin);
  return cortesDeSujeto(sujeto, totalPalabras).some((corte) => a < corte && corte <= b);
}

export function pisaOtroGrupo(
  inicio: number,
  fin: number,
  grupos: readonly GrupoMarcado[],
  ignorarIndice = -1,
): boolean {
  const a = Math.min(inicio, fin);
  const b = Math.max(inicio, fin);
  return grupos.some((g, i) => i !== ignorarIndice && a <= g.fin && g.inicio <= b);
}

export function serializarGrupos(grupos: readonly GrupoMarcado[]): string {
  return [...grupos]
    .sort((a, b) => a.inicio - b.inicio || a.fin - b.fin)
    .map((g) => `${g.inicio}-${g.fin}:${g.sigla}`)
    .join(";");
}

/** Lee `grupos` ignorando trozos ilegibles, fuera de rango, con sigla desconocida o superpuestos. */
export function parsearGrupos(
  texto: string | undefined,
  totalPalabras: number,
  siglasValidas?: readonly string[],
): GrupoMarcado[] {
  if (!texto || typeof texto !== "string" || totalPalabras <= 0) return [];
  const aceptadas = siglasValidas ? new Set(siglasValidas) : null;
  const resultado: GrupoMarcado[] = [];
  for (const trozo of texto.split(";")) {
    const limpio = trozo.trim();
    if (!limpio) continue;
    const match = limpio.match(/^(\d+)-(\d+):(.+)$/);
    if (!match) continue;
    const inicio = Number(match[1]);
    const fin = Number(match[2]);
    const sigla = match[3].trim();
    if (!Number.isInteger(inicio) || !Number.isInteger(fin) || inicio < 0 || inicio > fin || fin >= totalPalabras) {
      continue;
    }
    if (!sigla || (aceptadas && !aceptadas.has(sigla))) continue;
    if (pisaOtroGrupo(inicio, fin, resultado)) continue;
    resultado.push({ inicio, fin, sigla });
  }
  return resultado.sort((a, b) => a.inicio - b.inicio || a.fin - b.fin);
}

/** Texto para citar entre «»: sin la coma ni el punto que cierran la oración (los de una abreviatura se quedan). */
export function textoTramo(palabras: readonly string[], inicio: number, fin: number): string {
  const texto = palabras.slice(Math.max(0, inicio), fin + 1).join(" ").replace(/[,;:]$/, "");
  return fin >= palabras.length - 1 ? texto.replace(/(?<!\.)\.$/, "") : texto;
}

export function etiquetaSujeto(sujeto: Sujeto | null, palabras: readonly string[]): string {
  if (!sujeto) return "Sin marcar";
  if (sujeto.tipo === "tacito") return "Sujeto tácito (ST/P)";
  if (sujeto.tipo === "unimembre") return "Oración unimembre (OU – P)";
  return `Sujeto: «${textoTramo(palabras, sujeto.inicio, sujeto.fin)}»`;
}

export function estadoDePuntos(puntos: number): EstadoGrupo {
  if (puntos >= 1) return "bien";
  if (puntos > 0) return "medias";
  return "mal";
}
