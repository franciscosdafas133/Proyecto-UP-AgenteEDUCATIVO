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

// Lista de campos permitidos (T51): al navegador solo llega lo que la página dibuja (socratico.armar_vista).
// Un campo nuevo del motor no pasa hasta que se agregue aquí; así la clave no se filtra por olvido.
const CAMPOS_VISTA = [
  "fase", "tema", "caso", "total", "pregunta", "alt", "nivel", "niveles",
  "ayuda", "mensajes", "cita", "ideas", "repasar", "acciones",
] as const;
const CAMPOS_AYUDA = ["nivel", "tipo", "texto", "pagina"] as const;
const CAMPOS_TEXTO_ESTADO = ["texto", "estado"] as const;

type Objeto = Record<string, unknown>;
const esObjeto = (v: unknown): v is Objeto => Boolean(v) && typeof v === "object" && !Array.isArray(v);

function tomar(origen: unknown, campos: readonly string[]): Objeto | null {
  if (!esObjeto(origen)) return null;
  const copia: Objeto = {};
  for (const campo of campos) if (campo in origen) copia[campo] = structuredClone(origen[campo]);
  return copia;
}

function listaDe(valor: unknown, campos: readonly string[]): Objeto[] | undefined {
  if (!Array.isArray(valor)) return undefined;
  return valor.map((v) => tomar(v, campos)).filter((v): v is Objeto => v !== null);
}

export function sinClave(vista: Vista): Vista {
  const limpia = tomar(vista, CAMPOS_VISTA) ?? {};
  if ("ayuda" in limpia) limpia.ayuda = tomar(limpia.ayuda, CAMPOS_AYUDA);
  if ("cita" in limpia) limpia.cita = tomar(limpia.cita, ["texto", "pagina"]);
  if ("mensajes" in limpia) limpia.mensajes = listaDe(limpia.mensajes, ["tipo", "texto"]) ?? [];
  if ("ideas" in limpia) limpia.ideas = listaDe(limpia.ideas, CAMPOS_TEXTO_ESTADO) ?? [];
  if ("repasar" in limpia) limpia.repasar = listaDe(limpia.repasar, CAMPOS_TEXTO_ESTADO);
  return limpia as Vista;
}

export function esRespuestaMotor(valor: unknown): valor is RespuestaMotor {
  return Boolean(valor) && typeof valor === "object" && "ok" in (valor as object);
}
