// Prueba de entrada (/prueba): lo que comparten la pantalla y la ruta. Sin claves: el navegador nunca las recibe.

/** `sola`: no se marca junto con otra, como «Ninguna». */
export type Opcion = { id: string; texto: string; sola?: true };
export type Pregunta = { id: string; tipo: "opcion" | "texto"; consigna: string; texto: string | null; opciones: Opcion[] | null };
export type PreguntaEncuesta = {
  id: string; parte: string; tipo: "opcion" | "varias" | "numero" | "escala"; consigna: string; opciones: Opcion[] | null;
};
export type Forma = {
  instrucciones: string;
  preguntas: Pregunta[];
  parrafo: { id: string; consigna: string; texto: string };
};

/** Lo que falta no tiene entrada; el párrafo es null mientras el alumno no lo toque. */
export type Respuestas = { preguntas: Record<string, string>; parrafo: string | null };
export type RespuestasEncuesta = Record<string, string | string[]>;

/** Una parte abierta. La prueba y la encuesta se guardan y se entregan por separado, con las mismas reglas. */
export type Abierta<R> = {
  momento: string; id: string; version: number; editor: string | null; paso: number;
  /** El último número que guardó cada pestaña. */
  pasos: Record<string, number>; posicion: number; respuestas: R;
};
export type EnCurso = Abierta<Respuestas> & { estado: "en_curso"; forma: Forma };
export type EncuestaAbierta = Abierta<RespuestasEncuesta> & { estado: "encuesta"; encuesta: PreguntaEncuesta[] };
export type Vista =
  | { estado: "cerrada"; guardada: boolean }
  | { estado: "fuera_de_lista"; correo: string }
  | { estado: "sin_prueba" }
  | { estado: "codigo" | "terminada"; momento: string }
  | EnCurso
  | EncuestaAbierta;

export const MAX_TEXTO = 1500;
export const MAX_PARRAFO = 6000;
/** Un entero del 0 al 20. */
export const NUMERO = /^(1?\d|20)$/;

function objeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === "object" && valor !== null && !Array.isArray(valor);
}

// La base no puede guardar el carácter nulo ni medio emoji. Todo lo demás queda como se escribió.
function guardable(texto: string) {
  return texto.replace(/\u0000|\p{Surrogate}/gu, "\uFFFD");
}

/** Las respuestas, solo si calzan con las preguntas de esta forma; si no, null. */
export function validarRespuestas(forma: Forma, crudo: unknown): Respuestas | null {
  if (!objeto(crudo) || !objeto(crudo.preguntas)) return null;
  const limpias: Respuestas = { preguntas: {}, parrafo: null };

  const preguntas = new Map(forma.preguntas.map((p) => [p.id, p]));
  for (const [id, valor] of Object.entries(crudo.preguntas)) {
    const pregunta = preguntas.get(id);
    if (!pregunta || typeof valor !== "string") return null;
    if (pregunta.tipo === "opcion" ? !pregunta.opciones?.some((o) => o.id === valor) : valor.length > MAX_TEXTO) return null;
    limpias.preguntas[id] = guardable(valor);
  }

  if (typeof crudo.parrafo === "string" && crudo.parrafo.length <= MAX_PARRAFO) limpias.parrafo = guardable(crudo.parrafo);
  else if (crudo.parrafo !== null) return null;
  return limpias;
}

/** Lo mismo para la encuesta. */
export function validarEncuesta(encuesta: PreguntaEncuesta[], crudo: unknown): RespuestasEncuesta | null {
  if (!objeto(crudo)) return null;
  const limpias: RespuestasEncuesta = {};
  const habitos = new Map(encuesta.map((p) => [p.id, p]));
  for (const [id, valor] of Object.entries(crudo)) {
    const pregunta = habitos.get(id);
    if (!pregunta) return null;
    const existe = (v: unknown) => pregunta.opciones?.some((o) => o.id === v) ?? false;
    if (pregunta.tipo === "varias") {
      if (!Array.isArray(valor) || !valor.every(existe) || new Set(valor).size !== valor.length) return null;
      if (valor.length > 1 && pregunta.opciones?.some((o) => o.sola && valor.includes(o.id))) return null;
      limpias[id] = valor;
    } else {
      if (typeof valor !== "string" || !(pregunta.tipo === "numero" ? NUMERO.test(valor) : existe(valor))) return null;
      limpias[id] = valor;
    }
  }
  return limpias;
}

/** Sin contar espacios ni saltos: ninguna corrección del párrafo es solo de espacios. */
const plano = (texto: string) => texto.replace(/\s+/g, " ").trim();

/** Los ids de lo que falta en la prueba. El párrafo falta si está vacío o sin ningún cambio. */
export function faltantes({ preguntas, parrafo }: Forma, r: Respuestas): string[] {
  const ids = preguntas.filter((p) => !r.preguntas[p.id]?.trim()).map((p) => p.id);
  return !r.parrafo?.trim() || plano(r.parrafo) === plano(parrafo.texto) ? [...ids, parrafo.id] : ids;
}

/** Los de la encuesta. */
export function sinResponder(encuesta: PreguntaEncuesta[], r: RespuestasEncuesta): string[] {
  return encuesta.filter(({ id }) => !r[id]?.length).map((p) => p.id);
}
