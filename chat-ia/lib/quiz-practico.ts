import { z } from "zod";

const formato = z.enum(["sintaxis", "puntuacion", "proposiciones", "conjunciones", "adjetivos",
  "adverbios", "normativa", "redaccion", "texto", "eleccion", "marcar", "sopa"]);
// Topes de lo que manda el navegador. Un ítem tiene un campo por palabra (o por límite)
// del texto y la redacción admite 5000 caracteres; el quiz más largo tiene 31 ítems.
export const MAX_CAMPOS_ITEM = 400;
export const MAX_ITEMS_RESPUESTAS = 40;
export const MAX_TEXTO_RESPUESTAS = 100_000;
const cuantas = (valor: object) => Object.keys(valor).length;
const respuesta = z.record(z.string().max(20), z.string().max(5000))
  .refine((valor) => cuantas(valor) <= MAX_CAMPOS_ITEM, "Demasiados campos.");
const respuestas = z.record(z.string().max(30), respuesta)
  .refine((valor) => cuantas(valor) <= MAX_ITEMS_RESPUESTAS, "Demasiados ítems.")
  .refine((valor) => Object.values(valor).reduce((total, campos) =>
    total + Object.values(campos).reduce((suma, texto) => suma + texto.length, 0), 0) <= MAX_TEXTO_RESPUESTAS,
  "Respuestas demasiado largas.");
export const modoQuiz = z.enum(["parcial", "final", "temas"]);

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
const resultado = z.object({
  id: z.string(), tema: z.string(), formato, puntos: z.number(), maximo: z.number(), tipoError: z.string(),
  fraccion: z.number(), mal: z.array(z.string()),
  faltas: z.array(z.object({ escrita: z.string(), correcta: z.string() })),
  clave: respuesta.optional(), explicacion: z.string(),
  pendiente: z.enum(["alternativas", "redaccion"]).optional(),
});

export const armado = z.object({
  ok: z.literal(true), secciones, tiempos: z.array(z.number().int().positive()).length(3),
  vistas: z.array(item.extend({ campos: z.array(campo) })),
  // El quiz salió con menos preguntas de las pedidas (generación en vivo incompleta).
  aviso: z.string().max(300).optional(),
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
  return Object.fromEntries(estado.vistas.map((item) => [
    item.id,
    Object.fromEntries(item.campos.map((campo) => {
      const valores = recibidas[item.id] ?? {};
      const texto = (valores[campo.id] ?? "").trim();
      if (campo.id === "limite2" && (!valores.limite?.endsWith(" P/S")
        || Number(texto.split(" ")[0]) <= Number(valores.limite.split(" ")[0]))) return [campo.id, ""];
      return [campo.id, campo.opciones.length && !campo.opciones.includes(texto) ? "" : texto];
    })),
  ]));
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

export function modoDelPedido(pedido: string): z.infer<typeof modoQuiz> {
  if (/^(parcial|final)$/i.test(pedido.trim())) return pedido.trim().toLowerCase() as "parcial" | "final";
  const evaluacion = pedido.match(/\b(?:para (?:mi |el )?|(?:simulacro|examen|evaluaci[oó]n) (?:de |del )?)(parcial|final)\b/i);
  if (evaluacion?.[1]) return evaluacion[1].toLowerCase() as "parcial" | "final";
  return "temas";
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
