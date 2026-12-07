import { z } from "zod";

const mensaje = z.object({
  role: z.enum(["user", "assistant"]),
  content: z.string()
    .max(4000)
    .refine((valor) => !/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u200B-\u200D\uFEFF]/.test(valor))
    .transform((valor) => valor.trim())
    .refine((valor) => valor.length >= 1),
});

const cuerpo = z.object({
  messages: z.array(mensaje).min(1).max(20),
  sesionId: z.string().optional(),
  regenerar: z.boolean().optional(),
  turnoId: z.string().uuid().optional(),
  solicitudId: z.uuid().optional(),
}).refine((dato) => dato.messages.at(-1)?.role === "user", {
  message: "El último mensaje debe ser del alumno",
});

export type MensajeValido = z.infer<typeof mensaje>;

export function validarCuerpo(entrada: unknown): ({ ok: true } & {
  messages: MensajeValido[];
  sesionId: string;
  regenerar: boolean;
  turnoId: string | null;
  solicitudId: string | null;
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
  };
}

export const CUPO_HORA = 60;

export function cupoSuperado(turnosEnLaHora: number): boolean {
  return turnosEnLaHora >= CUPO_HORA;
}
