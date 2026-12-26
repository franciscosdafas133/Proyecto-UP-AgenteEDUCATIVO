import { z } from "zod";
import { anonimizar } from "./anonimizar";
import { TEMAS } from "./temas";

export const MAX_SUGERENCIA = 1000;
export const PANTALLAS_SUGERENCIA = ["chat", "quiz", "practica", "repaso"] as const;
export type PantallaSugerencia = (typeof PANTALLAS_SUGERENCIA)[number];

const IDS_TEMA = new Set(TEMAS.map((t) => t.id));

export type ContextoSugerencia = {
  pantalla: PantallaSugerencia;
  turnoId?: string;
  quizId?: string;
  preguntaId?: string;
  practicaId?: string;
  tema?: string;
};

export const pedidoSugerencia = z.object({
  pantalla: z.enum(PANTALLAS_SUGERENCIA),
  texto: z.string()
    .max(MAX_SUGERENCIA, `Tu sugerencia puede tener hasta ${MAX_SUGERENCIA} caracteres.`)
    .refine((s) => s.trim().length > 0, "Escribe tu sugerencia antes de enviar."),
  turnoId: z.string().uuid().optional(),
  quizId: z.string().uuid().optional(),
  preguntaId: z.string().trim().min(1).max(120).optional(),
  practicaId: z.string().uuid().optional(),
  tema: z.string().refine((id) => IDS_TEMA.has(id), "Tema no válido.").optional(),
  solicitudId: z.string().uuid().optional(),
}).refine((p) => !p.preguntaId || Boolean(p.quizId), {
  message: "Falta el quiz de esa pregunta.",
  path: ["quizId"],
});

export function anonimizarSugerencia(texto: string): string {
  const limpio = anonimizar(texto.trim()).trim();
  const puntos = Array.from(limpio);
  if (puntos.length <= MAX_SUGERENCIA) return limpio;
  // Si reemplazar datos cortos (p. ej. un nombre) por una etiqueta supera el tope, se recorta al máximo permitido.
  return puntos.slice(0, MAX_SUGERENCIA).join("").trimEnd();
}

export function tienePreguntaEnQuiz(estado: unknown, preguntaId: string): boolean {
  if (!estado || typeof estado !== "object" || Array.isArray(estado)) return false;
  const obj = estado as { vistas?: unknown };
  return Array.isArray(obj.vistas)
    && obj.vistas.some((v) => v && typeof v === "object" && (v as { id?: unknown }).id === preguntaId);
}
