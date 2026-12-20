import { z } from "zod";
import { temaPorId, SIN_TEMA, type Tema } from "@/lib/temas";

// Práctica socrática: el motor vive en Python (workflow/arquitectura/material/socratico.py).
// Aquí solo se valida lo que manda el navegador y se arma lo que se le devuelve.

export const ACCIONES = ["iniciar", "abrir", "responder", "ayuda", "no_se", "opcion", "siguiente", "parecido", "repasar", "saltar"] as const;
export type Accion = (typeof ACCIONES)[number];

const cuerpo = z.object({
  accion: z.enum(ACCIONES),
  temaId: z.string().regex(/^[a-z0-9-]{1,64}$/),
  practicaId: z.string().uuid().optional(),
  version: z.number().int().positive().optional(),
  operacion: z.string().uuid().optional(),
  texto: z.string().max(1500)
    .refine((valor) => !/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F​-‍﻿]/.test(valor))
    .optional(),
  opcion: z.number().int().min(0).max(2).optional(),
});

export type PedidoPractica = { accion: Accion; tema: Tema; practicaId: string | null; texto: string; opcion: number | null;
  version?: number; operacion?: string };

export function validarPractica(entrada: unknown): { ok: true; pedido: PedidoPractica } | { ok: false } {
  const parsed = cuerpo.safeParse(entrada);
  if (!parsed.success) return { ok: false };
  const tema = temaPorId(parsed.data.temaId);
  if (!tema || tema.id === SIN_TEMA.id) return { ok: false };
  if (parsed.data.accion !== "iniciar" && parsed.data.accion !== "abrir"
    && (!parsed.data.practicaId || !parsed.data.version || !parsed.data.operacion)) return { ok: false };
  return {
    ok: true,
    pedido: {
      accion: parsed.data.accion,
      tema,
      practicaId: parsed.data.practicaId ?? null,
      version: parsed.data.version,
      operacion: parsed.data.operacion,
      texto: (parsed.data.texto ?? "").trim(),
      opcion: parsed.data.opcion ?? null,
    },
  };
}

// Cupo propio: las llamadas son cortas y no deben quitarle lugar al chat (2 cupos).
const MAXIMO = 6;
let enCurso = 0;
export function tomarCupoPractica(): boolean {
  if (enCurso >= MAXIMO) return false;
  enCurso += 1;
  return true;
}
export function soltarCupoPractica(): void {
  enCurso = Math.max(0, enCurso - 1);
}

// Si generar el banco de un tema falla, no se vuelve a pagar (hasta 32k tokens de salida) en cada
// «iniciar»: el tema queda en pausa unos minutos en este proceso.
export const PAUSA_BANCO_MS = 10 * 60_000;
const bancoFallido = new Map<string, number>();

export function bancoEnPausa(tema: string, ahora = Date.now()): boolean {
  const hasta = bancoFallido.get(tema);
  if (hasta === undefined) return false;
  if (hasta > ahora) return true;
  bancoFallido.delete(tema);
  return false;
}

export function pausarBanco(tema: string, ahora = Date.now()): void {
  bancoFallido.set(tema, ahora + PAUSA_BANCO_MS);
}

export function olvidarPausasBanco(): void {
  bancoFallido.clear();
}

export type Mensaje = { tipo: "ok" | "sigue" | "info" | "aviso" | "ayuda"; texto: string };
// TASK-61/67: niveles 1 y 2 son preguntas socráticas («pista»), 3 el hueco y 4 la respuesta (pide una analogía).
// El motor arma la vista en cada paso: una práctica guardada con la escalera anterior ya llega así.
export type Ayuda =
  | { nivel: 1 | 2; tipo: "pista"; texto: string }
  | { nivel: 3; tipo: "hueco"; texto: string }
  | { nivel: 4; tipo: "respuesta"; texto: string; pagina: number };

export type Vista = {
  fase: "principal" | "comprobacion" | "cierre" | "fin";
  tema: string;
  caso: number;
  total: number;
  pregunta?: string;
  alt?: string | null;
  nivel?: number;
  niveles?: number[];
  ayuda?: Ayuda | null;
  mensajes: Mensaje[];
  cita?: { texto: string; pagina: number } | null;
  ideas: { texto: string; estado: string }[];
  repasar?: { texto: string; estado: string }[];
  acciones: string[];
};

export type RespuestaMotor = {
  ok: boolean;
  error?: string;
  banco?: unknown;
  huella?: string;
  origen?: string;
  estado?: unknown;
  vista?: Vista;
  evento?: {
    fase: string;
    caso: number;
    accion: string;
    rama: string | null;
    nivel: number;
    resultado: string | null;
    revelo: boolean;
    clasificador: string | null;
  };
};

// Lo que el banco tiene y el navegador nunca debe ver: la clave de cada pregunta.
const CLAVE = ["partes", "errores", "correcta", "idea", "frase", "pasaje", "hueco", "claves", "casos", "cierre"];

export function sinClave(vista: Vista): Vista {
  const limpia = JSON.parse(JSON.stringify(vista)) as Vista & Record<string, unknown>;
  for (const campo of CLAVE) delete limpia[campo];
  if (limpia.ayuda && "correcta" in limpia.ayuda) delete (limpia.ayuda as Record<string, unknown>).correcta;
  return limpia;
}

export function esRespuestaMotor(valor: unknown): valor is RespuestaMotor {
  return Boolean(valor) && typeof valor === "object" && "ok" in (valor as object);
}
