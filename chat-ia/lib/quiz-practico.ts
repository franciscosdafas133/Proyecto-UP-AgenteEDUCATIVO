import { z } from "zod";

const formato = z.enum(["sintaxis", "puntuacion", "proposiciones", "conjunciones", "adjetivos",
  "adverbios", "normativa", "redaccion", "texto", "eleccion", "marcar"]);
const respuesta = z.record(z.string().max(20), z.string().max(5000));
const respuestas = z.record(z.string().max(30), respuesta);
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
const item = z.object({ id: z.string(), tema: z.string(), formato, enunciado: z.string(), texto: z.string() });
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
  textoCifrado: z.string().optional(),
});

export type EstadoQuiz = z.infer<typeof estadoQuiz>;
export type ItemQuiz = z.infer<typeof armado>["vistas"][number];
export type RespuestasQuiz = z.infer<typeof respuestas>;
export type ResultadoQuiz = z.infer<typeof resultado>;

export function vistaQuiz(id: string, titulo: string, version: number, estado: EstadoQuiz) {
  const { vistas, tiempos, respuestas, posicion, restante, finaliza, resultados, entregado, aviso } = estado;
  return { id, titulo, version, tiempos, respuestas, posicion, restante, finaliza, resultados, entregado, aviso,
    secciones: estado.secciones.map((s) => ({
      titulo: s.titulo,
      puntos: s.puntos,
      items: s.items.map((i) => vistas.find((v) => v.id === i.id)!),
    })),
  };
}
export type VistaQuiz = ReturnType<typeof vistaQuiz>;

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

/** Palabra de quiz tolerante a erratas: «quizz», «quis», «kiz», «cuestonario», «exámen», «prueva», «simulaco»… */
// El lookahead final evita que «quizás» cuente como «quiz» (en JS, \b no ve la «á» como letra).
const QUIZ = String.raw`(?:(?:qu|k)[iy][sz]{1,2}(?:es)?|[cq]u?e?st?[iy]?on[aá]rios?|ex[aá]m[eé]n(?:es)?|prue[bv]as?|simul?a?cros?)(?![a-záéíóúüñ])`;
export const PALABRA_QUIZ = new RegExp(String.raw`\b${QUIZ}\b`, "i");

export function pideQuiz(texto: string): boolean {
  return new RegExp(String.raw`\b(hazme|haz|hacer|hagamos|quiero|quisiera|puedes|dame|arma|genera|prepara|crea|necesito|practicar|practiquemos|simular|empezar|otro|otra)\b.{0,75}\b(${QUIZ}|parcial|final)\b`, "i").test(texto)
    || new RegExp(String.raw`^${QUIZ}\b`, "i").test(texto.trim())
    || /^(?:(?:quiero )?practicar )?(?:para (?:mi |la )?)?(?:pc|pr[aá]ctica calificada(?: n[uú]mero)?)\s*[1-3][.?!]?$/i.test(texto.trim())
    || /^para (?:mi|el) (?:parcial|final)[.?!]?$/i.test(texto.trim());
}

export function pideFoto(texto: string): boolean {
  return /\b(?:foto|imagen|jpe?g|png|pdf|a mano|manuscrit[oa])\b/i.test(texto)
    && /\b(?:revis[ae]\w*|sub[ei]\w*|carg[ae]\w*|adjunt[ae]\w*|tengo|corrig[ea]\w*)\b/i.test(texto);
}
