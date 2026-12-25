// Resultados de la prueba de entrada y de salida: corrige, suma y resume. Funciones puras, sin modelos: lo que el programa no
// puede asegurar queda por revisar y lo decide una persona.
import { revisarParrafo, type ErrorParrafo, type Tramo } from "./diagnostico-parrafo";
import type { Forma, Respuestas } from "./prueba-entrada";
import { temaPorId } from "./temas";

export type Claves = {
  preguntas: { id: string; unidad: number; contenido: string; tipo: "opcion" | "texto"; puntos: number; clave: string[]; porque: string }[];
  parrafo: { puntos: number; errores: ErrorParrafo[] };
};
export type FormaPrueba = { forma: string; version: string; contenido: Forma; claves: Claves | null };
export type Decision = { item: string; acierto: boolean; cuando: string; quien: string | null };
export type Intento = {
  id: string; forma: string; version: string; respuestas: Respuestas; posicion: number;
  empezado: string; actualizado: string; entregado: string | null; decisiones: Decision[];
};
export type Persona = {
  /** El nombre o, con los nombres ocultos, el número. */
  etiqueta: string; correo: string | null; inscrito: boolean; ingreso: boolean; ensayo: boolean; intento: Intento | null;
};
export type Diagnostico = { activa: boolean; formas: FormaPrueba[]; personas: Persona[] };

export type Item = {
  /** El id de la pregunta, o «parrafo:» y el id del error. */
  item: string; contenido: string; puntos: number;
  /** null: el programa no lo sabe y nadie lo ha decidido. */
  acierto: boolean | null;
  porRevisar: boolean; decision?: Decision;
};
export type Correccion = {
  items: Item[]; puntos: number; maximo: number; porRevisar: number;
  /** Los puntos que tendría si está bien todo lo que el programa no supo corregir. */
  hasta: number;
  tramos: Tramo[]; otros: { antes: string; ahora: string }[];
};

const redondear = (n: number) => Math.round(n * 100) / 100;
const sumar = <T>(lista: T[], valor: (x: T) => number) => redondear(lista.reduce((total, x) => total + valor(x), 0));

/** Sin contar espacios de más, la mayúscula con que empieza ni el punto final. Las tildes, las comas y las demás mayúsculas sí cuentan. */
function comparable(texto: string): string {
  const limpio = texto.normalize("NFC").replace(/\s+/g, " ").trim().replace(/(?<![.…])\s?\.$/, "");
  return limpio.charAt(0).toLowerCase() + limpio.slice(1);
}

export const formaDe = (formas: FormaPrueba[], { forma, version }: Pick<Intento, "forma" | "version">) =>
  formas.find((f) => f.forma === forma && f.version === version);

/** La corrección de una prueba entregada. null: no la entregó o no están las claves de su forma y versión exactas. */
export function corregir(intento: Intento, formas: FormaPrueba[]): Correccion | null {
  const forma = formaDe(formas, intento);
  if (!intento.entregado || !forma?.claves) return null;
  const { preguntas, parrafo } = forma.claves;
  const decisiones = new Map(intento.decisiones.map((decision) => [decision.item, decision]));
  const conDecision = (item: Omit<Item, "porRevisar">, seguro: boolean): Item => {
    const decision = decisiones.get(item.item);
    return decision ? { ...item, acierto: decision.acierto, porRevisar: false, decision } : { ...item, porRevisar: !seguro };
  };
  const revision = revisarParrafo(forma.contenido.parrafo.texto, intento.respuestas.parrafo ?? "", parrafo.errores);
  const items = [
    ...preguntas.map(({ id, contenido, puntos, tipo, clave }) => {
      const respuesta = intento.respuestas.preguntas[id] ?? "";
      if (tipo === "opcion") return { item: id, contenido, puntos, acierto: clave.includes(respuesta), porRevisar: false };
      const coincide = clave.some((valor) => comparable(valor) === comparable(respuesta));
      return conDecision({ item: id, contenido, puntos, acierto: coincide || null }, coincide);
    }),
    // Lo que se propone del párrafo suma mientras nadie lo revise, pero el puntaje sigue provisional.
    ...parrafo.errores.map(({ id, contenido }) => conDecision({
      item: `parrafo:${id}`, contenido, puntos: parrafo.puntos / parrafo.errores.length, acierto: revision.propuestas[id],
    }, false)),
  ];
  return {
    items, tramos: revision.tramos, otros: revision.otros,
    puntos: sumar(items, ({ acierto, puntos }) => acierto ? puntos : 0),
    hasta: sumar(items, ({ acierto, puntos }) => acierto === false ? 0 : puntos),
    maximo: sumar(items, ({ puntos }) => puntos),
    porRevisar: items.filter(({ porRevisar }) => porRevisar).length,
  };
}

export type Situacion = "curso" | "entrego" | "ingreso" | "falta";
export function situacion({ intento, ingreso }: Persona): Situacion {
  if (intento) return intento.entregado ? "entrego" : "curso";
  return ingreso ? "ingreso" : "falta";
}

/** Por dónde va quien no ha entregado. Las pantallas son las de components/PruebaEntrada: instrucciones, preguntas, párrafo y entrega. */
export function avance({ posicion, respuestas }: Intento, forma: FormaPrueba | undefined): string {
  if (!forma) return "En curso";
  const total = forma.contenido.preguntas.length;
  const respondidas = Object.values(respuestas.preguntas).filter((texto) => texto.trim()).length;
  const lugar = posicion === 0 ? "En las instrucciones" : posicion <= total ? `En la pregunta ${posicion} de ${total}`
    : posicion === total + 1 ? "En el párrafo" : "Por entregar";
  return `${lugar} · ${respondidas} respondidas`;
}

export function conteos(personas: Persona[]) {
  return {
    inscritos: personas.filter(({ inscrito }) => inscrito).length,
    empezaron: personas.filter(({ intento }) => intento).length,
    entregaron: personas.filter(({ intento }) => intento?.entregado).length,
    faltan: personas.filter(({ inscrito, intento }) => inscrito && !intento?.entregado).length,
  };
}

/** Puntos logrados sobre los posibles. Lo que el programa no supo corregir no cuenta ni a favor ni en contra. */
export type Acierto = { clave: string; logrado: number; posible: number; sinSaber: number };

function acierto(pares: [string, Item][]): Acierto[] {
  const grupos = new Map<string, Item[]>();
  for (const [clave, item] of pares) grupos.set(clave, [...(grupos.get(clave) ?? []), item]);
  return [...grupos].map(([clave, items]) => ({
    clave,
    logrado: sumar(items, (item) => item.acierto ? item.puntos : 0),
    posible: sumar(items, (item) => item.acierto === null ? 0 : item.puntos),
    sinSaber: items.filter((item) => item.acierto === null).length,
  }));
}

export const PARTES = 5;

/** El grupo. Cada prueba va con la letra de su forma: el mismo id es otra pregunta en la otra forma. */
export function resumir(pruebas: { forma: string; correccion: Correccion }[]) {
  const correcciones = pruebas.map(({ correccion }) => correccion);
  const maximo = Math.max(0, ...correcciones.map((c) => c.maximo));
  const total = correcciones.reduce((suma, c) => suma + c.maximo, 0);
  // Sobre lo posible de cada una, por si las dos formas no valieran lo mismo.
  const promedio = (valor: (c: Correccion) => number) => total ? redondear(sumar(correcciones, valor) / total * maximo) : 0;
  const barras: number[] = Array(PARTES).fill(0);
  for (const c of correcciones) barras[Math.min(PARTES - 1, Math.floor(c.puntos / c.maximo * PARTES + 1e-9))] += 1;
  const todos = pruebas.flatMap(({ forma, correccion }) => correccion.items.map((item) => ({ forma, item })));
  return {
    maximo, promedio: promedio((c) => c.puntos), hasta: promedio((c) => c.hasta), barras,
    porRevisar: correcciones.reduce((suma, c) => suma + c.porRevisar, 0),
    temas: acierto(todos.map(({ item }) => [item.contenido, item]))
      .sort((a, b) => a.logrado / (a.posible || 1) - b.logrado / (b.posible || 1) || a.clave.localeCompare(b.clave, "es")),
    items: new Map(acierto(todos.map(({ forma, item }) => [`${forma} ${item.item}`, item])).map((fila) => [fila.clave, fila])),
  };
}

export const nombreContenido = (contenido: string) => temaPorId(contenido)?.nombre ?? contenido;
const decimal = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 });
export const numero = (n: number) => decimal.format(n);
/** Lo que va de empezar a entregar, también si dejó la prueba y volvió. */
export const minutos = (desde: string, hasta: string) => Math.max(1, Math.round((Date.parse(hasta) - Date.parse(desde)) / 60_000));
