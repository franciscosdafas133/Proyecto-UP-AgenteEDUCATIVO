import { z } from "zod";
import { palabrasDeOracion, parsearGrupos, serializarGrupos, siglasDeItem } from "./analisis-grupos";
import calendario from "./calendario-2027-0.json";
import { normalizar } from "./temas";

const formato = z.enum(["sintaxis", "puntuacion", "proposiciones", "conjunciones", "adjetivos",
  "adverbios", "normativa", "redaccion", "texto", "eleccion", "marcar", "sopa"]);
// Topes de lo que manda el navegador. Un ítem tiene un campo por palabra (o por límite)
// del texto y la redacción admite 5000 caracteres; el quiz más largo tiene 31 ítems.
export const MAX_CAMPOS_ITEM = 400;
export const MAX_ITEMS_RESPUESTAS = 40;
export const MAX_TEXTO_RESPUESTAS = 100_000;
// El corrector ignora un `grupos` más largo.
const MAX_TEXTO_GRUPOS = 2000;
const cuantas = (valor: object) => Object.keys(valor).length;
const respuesta = z.record(z.string().max(20), z.string().max(5000))
  .refine((valor) => cuantas(valor) <= MAX_CAMPOS_ITEM, "Demasiados campos.");
const respuestas = z.record(z.string().max(30), respuesta)
  .refine((valor) => cuantas(valor) <= MAX_ITEMS_RESPUESTAS, "Demasiados ítems.")
  .refine((valor) => Object.values(valor).reduce((total, campos) =>
    total + Object.values(campos).reduce((suma, texto) => suma + texto.length, 0), 0) <= MAX_TEXTO_RESPUESTAS,
  "Respuestas demasiado largas.");
export const modoQuiz = z.enum(["practica-1", "parcial", "practica-2", "practica-3", "final", "temas"]);
type Modo = z.infer<typeof modoQuiz>;
export const TITULO_SIMULACRO: Record<Exclude<Modo, "temas">, string> = {
  "practica-1": "Simulacro de la Práctica 1", parcial: "Simulacro del parcial",
  "practica-2": "Simulacro de la Práctica 2", "practica-3": "Simulacro de la Práctica 3", final: "Simulacro del final",
};
const DIA = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "long", timeZone: "UTC" });

/** Las evaluaciones del calendario con su fecha. Va primero la próxima, que calcula el servidor con la hora de Lima. */
export function simulacros(proxima: string | null) {
  const lista = calendario.evaluaciones.map(({ id, fecha }) => {
    const modo = id as Exclude<Modo, "temas">;
    return { modo, nombre: `${TITULO_SIMULACRO[modo]} · ${DIA.format(new Date(fecha))}` };
  });
  const primera = Math.max(0, lista.findIndex(({ modo }) => modo === proxima));
  return [...lista.slice(primera), ...lista.slice(0, primera)];
}

export const pedidoQuiz = z.discriminatedUnion("accion", [
  z.object({ accion: z.literal("armar"), modo: modoQuiz, temas: z.array(z.string().max(30)).max(21),
    pedido: z.string().max(300).optional() }),
  z.object({ accion: z.literal("abrir"), id: z.string().uuid() }),
  z.object({ accion: z.literal("reloj"), id: z.string().uuid(), minutos: z.number().int().positive() }),
  z.object({ accion: z.literal("reanudar"), id: z.string().uuid() }),
  z.object({ accion: z.enum(["guardar", "pausar", "entregar", "borrador"]), id: z.string().uuid(),
    respuestas, posicion: z.number().int().min(0).max(30), version: z.number().int().positive() }),
]);

const campo = z.object({ id: z.string(), etiqueta: z.string(), opciones: z.array(z.string()) });
const item = z.object({
  id: z.string(),
  tema: z.string(),
  formato,
  enunciado: z.string(),
  texto: z.string(),
  fuente: z.string().optional(),
  // Estímulo visual del solucionario (viñetas, gráfico, cómic): data URI y su descripción.
  imagen: z.object({ src: z.string().regex(/^data:image\/(?:jpeg|png|webp);base64,/).optional(), alt: z.string() }).optional(),
});
const itemPrivado = item.passthrough();
const secciones = z.array(z.object({
  titulo: z.string(), puntos: z.number().positive(), items: z.array(itemPrivado).min(1),
})).min(1).max(8);
const grupoResultado = z.object({
  inicio: z.number().int().min(0),
  fin: z.number().int().min(0),
  sigla: z.string(),
  puntos: z.number(),
  // La consigna no pedía esa función: no suma ni descuenta. Los resultados anteriores no lo traen.
  noPedido: z.boolean().optional(),
});
const resultado = z.object({
  id: z.string(), tema: z.string(), formato, puntos: z.number(), maximo: z.number(), tipoError: z.string(),
  fraccion: z.number(), mal: z.array(z.string()),
  faltas: z.array(z.object({ escrita: z.string(), correcta: z.string() })),
  clave: respuesta.optional(), explicacion: z.string(),
  grupos: z.array(grupoResultado).optional(),
  pendiente: z.enum(["alternativas", "redaccion"]).optional(),
});

export const armado = z.object({
  ok: z.literal(true), secciones, tiempos: z.array(z.number().int().positive()).length(3),
  vistas: z.array(item.extend({ campos: z.array(campo) })),
  // El quiz salió con menos preguntas o puntos, o sin algún tema que entra en la evaluación (los nombra).
  aviso: z.string().max(1000).optional(),
});
export const corregido = z.object({ ok: z.literal(true), resultados: z.array(resultado) });
export const estadoQuiz = armado.omit({ ok: true }).extend({
  respuestas, posicion: z.number().int(), restante: z.number().nullable(), finaliza: z.number().nullable(),
  resultados: z.array(resultado).nullable(),
  entregado: z.boolean().default(false),
  // Pausas usadas: con reloj, pausar sin límite permitiría consultar fuera del tiempo.
  pausas: z.number().int().min(0).default(0),
  textoCifrado: z.string().optional(),
});

export type EstadoQuiz = z.infer<typeof estadoQuiz>;
export type ItemQuiz = z.infer<typeof armado>["vistas"][number];
export type RespuestasQuiz = z.infer<typeof respuestas>;
export type ResultadoQuiz = z.infer<typeof resultado>;

export function vistaQuiz(id: string, titulo: string, version: number, estado: EstadoQuiz) {
  const { vistas, tiempos, respuestas, posicion, restante, finaliza, resultados, entregado, aviso } = estado;
  // `servidor`: hora del servidor al responder. El navegador mide el reloj con ella, no con la de la computadora.
  return { id, titulo, version, tiempos, respuestas, posicion, restante, finaliza, resultados, entregado, aviso, servidor: Date.now(),
    secciones: estado.secciones.map((s) => ({
      titulo: s.titulo,
      puntos: s.puntos,
      items: s.items.map((i) => vistas.find((v) => v.id === i.id)!),
    })),
  };
}
export type VistaQuiz = ReturnType<typeof vistaQuiz>;

/** Cuánto adelanta el reloj del servidor al de esta computadora. Sin hora del servidor, 0. */
export function desfaseServidor(servidor: number | undefined, recibido: number): number {
  return typeof servidor === "number" && Number.isFinite(servidor) ? servidor - recibido : 0;
}

/** Milisegundos que le quedan al quiz, medidos en la hora del servidor (finaliza la fija el servidor). */
export function restanteQuiz(
  vista: Pick<VistaQuiz, "finaliza" | "restante"> | null | undefined, ahoraLocal: number, desfase: number,
): number {
  if (!vista) return 0;
  return Math.max(0, (vista.finaliza ? vista.finaliza - (ahoraLocal + desfase) : vista.restante) ?? 0);
}

export const MAX_PAUSAS = 3;

// La entrega automática sale del navegador al llegar a 00:00; este margen cubre la red y un reloj algo desfasado.
export const GRACIA_ENTREGA_MS = 20_000;

export function aceptaRespuestas(estado: EstadoQuiz, ahora: number): boolean {
  return !estado.entregado && estado.finaliza !== null && ahora <= estado.finaliza + GRACIA_ENTREGA_MS;
}

export function limpiarRespuestas(estado: EstadoQuiz, recibidas: RespuestasQuiz): RespuestasQuiz {
  return Object.fromEntries(estado.vistas.map((item) => {
    const valores = recibidas[item.id] ?? {};
    const limpias = Object.fromEntries(item.campos.map((campo) => {
      const texto = (valores[campo.id] ?? "").trim();
      if (campo.id === "limite2" && (!valores.limite?.endsWith(" P/S")
        || Number(texto.split(" ")[0]) <= Number(valores.limite.split(" ")[0]))) return [campo.id, ""];
      return [campo.id, campo.opciones.length && !campo.opciones.includes(texto) ? "" : texto];
    }));
    // En la pantalla por grupos, `grupos` viaja aunque esté vacío para que el corrector sepa el formato.
    if (item.formato === "sintaxis" && "grupos" in valores) {
      const texto = valores.grupos ?? "";
      limpias.grupos = texto.length > MAX_TEXTO_GRUPOS ? ""
        : serializarGrupos(parsearGrupos(texto, palabrasDeOracion(item.texto).length, siglasDeItem(item)));
    }
    return [item.id, limpias];
  }));
}

export type AperturaQuiz = { pedido: string; id?: string };

/** Un enlace al quiz (/quiz?pedir=… o /quiz?id=…) se abre dentro del chat, no en otra página. */
export function enlaceQuiz(href: string, origen: string): AperturaQuiz | null {
  let url: URL;
  try {
    url = new URL(href, origen);
  } catch {
    return null;
  }
  if (url.origin !== new URL(origen).origin || url.pathname.replace(/\/$/, "") !== "/quiz") return null;
  const id = url.searchParams.get("id") ?? undefined;
  return { pedido: (url.searchParams.get("pedir") ?? "").slice(0, 300), ...(id ? { id } : {}) };
}

// «Práctica 3» y «final» también son palabras corrientes («práctica 3 preguntas», «final de la oración»):
// sin un «mi», «PC» o «calificada» delante, cuentan solo si ahí termina la frase. Ante la duda, «temas».
const NUMERO = String.raw`(?: numero| nro\.?| n\.? ?[°º]?)?[ -]*([1-3])\b`;
const FIN = String.raw`(?= por favor|\W*$|[,.;:?!)])`;
const PRACTICA = [new RegExp(String.raw`\b(?:pc|practica calificada|(?:la|mi) practica)${NUMERO}`), new RegExp(String.raw`\bpractica${NUMERO}${FIN}`)];
const EXAMEN = [/\bmi (parcial|final)\b/, /\b(?:el|del) (parcial)\b/,
  new RegExp(String.raw`(?:^|\b(?:para|sobre|simulacro|quiz|examen|evaluacion|un) (?:de |del |el )?)(parcial|final)${FIN}`)];

/** Qué simulacro pide el mensaje del chat. Es la única regla: el motor recibe el modo ya resuelto. */
export function modoDelPedido(pedido: string): Modo {
  const limpio = normalizar(pedido);
  const primero = (reglas: RegExp[]) => reglas.map((regla) => limpio.match(regla)?.[1]).find(Boolean);
  const practica = primero(PRACTICA);
  if (practica) return `practica-${practica as "1" | "2" | "3"}`;
  return (primero(EXAMEN) as "parcial" | "final" | undefined) ?? "temas";
}

// Avisos que el motor (quiz_practico.py) puede devolver al armar. Cualquier otro texto no llega al alumno.
const AVISOS_MOTOR = new Set([
  "Elige un tema que entre en el quiz.",
  "Todavía no hay suficientes ejercicios de este tema en el banco del curso. "
    + "Elige otro tema o practícalo en la práctica paso a paso.",
  "No encontré suficientes ejercicios distintos. Vuelve a intentar.",
]);

export function avisoArmado(motor: unknown): string {
  const error = motor && typeof motor === "object" && "error" in motor ? motor.error : null;
  return typeof error === "string" && AVISOS_MOTOR.has(error)
    ? error : "No pude armar un quiz con ejercicios comprobados.";
}

// Los clasificadores de intención viven en intencion.ts (un solo criterio con el servidor Python).
export { PALABRA_QUIZ, pideFoto, pideQuiz } from "./intencion";
