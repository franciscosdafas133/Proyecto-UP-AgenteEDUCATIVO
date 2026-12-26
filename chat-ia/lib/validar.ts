import { z } from "zod";
import { MAX_MENSAJE } from "@/lib/errores-chat";
import { MAX_TEXTO_ADJUNTO, MIME_DOCX } from "@/lib/preparar-adjunto";

// U+200D solo vale entre dos emojis (👩‍🏫, 🏳️‍🌈): suelto esconde texto.
const CONTROL = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u200B\u200C\uFEFF]|(?<![\p{Extended_Pictographic}\p{Emoji_Modifier}\uFE0F])\u200D|\u200D(?!\p{Extended_Pictographic})/u;
const CONTROL_Y_SALTO = /[\u0000-\u001F\u007F\u200B-\u200D\uFEFF]/;
const BASE64_RE = /^[A-Za-z0-9+/]+={0,2}$/;

const esBase64 = (valor: string) => valor.length % 4 === 0 && BASE64_RE.test(valor);

const mensaje = z.object({
  role: z.enum(["user", "assistant"]),
  content: z.string()
    .max(MAX_MENSAJE)
    .refine((valor) => !CONTROL.test(valor))
    .transform((valor) => valor.trim())
    .refine((valor) => valor.length >= 1),
});

const nombreAdjunto = z.string()
  .max(200)
  .refine((valor) => !CONTROL_Y_SALTO.test(valor))
  .transform((valor) => valor.trim())
  .refine((valor) => valor.length >= 1);

const textoAdjunto = z.string()
  .max(MAX_TEXTO_ADJUNTO)
  .refine((valor) => !CONTROL.test(valor))
  .transform((valor) => valor.trim())
  .refine((valor) => valor.length >= 1);

const imagenAdjunta = z.object({
  mimeType: z.enum(["image/jpeg", "image/png", "image/webp"]),
  datosBase64: z.string().min(8).max(860_000).refine(esBase64),
});

const adjunto = z.union([
  z.object({
    nombre: nombreAdjunto,
    tipo: z.literal("texto"),
    texto: textoAdjunto,
  }),
  z.object({
    nombre: nombreAdjunto,
    tipo: z.literal("imagen"),
    imagenes: z.array(imagenAdjunta).min(1).max(3),
  }),
  z.object({
    nombre: nombreAdjunto,
    tipo: z.literal("pdf"),
    texto: textoAdjunto.optional(),
    imagenes: z.array(imagenAdjunta).min(1).max(3).optional(),
    paginas: z.number().int().min(1).max(500).optional(),
  }).refine((dato) => Boolean(dato.texto || dato.imagenes?.length), {
    message: "El PDF debe incluir texto o imágenes",
  }),
  z.object({
    nombre: nombreAdjunto,
    tipo: z.literal("documento"),
    mimeType: z.literal(MIME_DOCX),
    datosBase64: z.string().min(16).max(3_500_000).refine(esBase64),
  }),
]);

const cuerpo = z.object({
  messages: z.array(mensaje).min(1).max(20),
  sesionId: z.string().max(64).optional(),
  regenerar: z.boolean().optional(),
  turnoId: z.string().uuid().optional(),
  solicitudId: z.uuid().optional(),
  adjunto: adjunto.optional(),
}).refine((dato) => dato.messages.at(-1)?.role === "user", {
  message: "El último mensaje debe ser del alumno",
});

export type MensajeValido = z.infer<typeof mensaje>;
export type AdjuntoValido = z.infer<typeof adjunto>;

export function validarCuerpo(entrada: unknown): ({ ok: true } & {
  messages: MensajeValido[];
  sesionId: string;
  regenerar: boolean;
  turnoId: string | null;
  solicitudId: string | null;
  adjunto: AdjuntoValido | null;
}) | { ok: false } {
  const parsed = cuerpo.safeParse(entrada);
  if (!parsed.success) return { ok: false };
  return {
    ok: true,
    messages: parsed.data.messages,
    sesionId: parsed.data.sesionId ?? "",
    regenerar: parsed.data.regenerar === true,
    turnoId: parsed.data.turnoId ?? null,
    solicitudId: parsed.data.solicitudId?.toLowerCase() ?? null,
    adjunto: parsed.data.adjunto ?? null,
  };
}

export const CUPO_HORA = 60;

export function cupoSuperado(turnosEnLaHora: number): boolean {
  return turnosEnLaHora >= CUPO_HORA;
}
