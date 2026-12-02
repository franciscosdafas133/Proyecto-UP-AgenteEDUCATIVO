import { z } from "zod";

const mensaje = z.object({
  role: z.enum(["user", "assistant"]),
  content: z.string().trim().min(1).max(4000),
});

const cuerpo = z.object({
  messages: z.array(mensaje).min(1).max(20),
  sesionId: z.string().optional(),
}).refine((dato) => dato.messages.at(-1)?.role === "user", {
  message: "El último mensaje debe ser del alumno",
});

export type MensajeValido = z.infer<typeof mensaje>;

export function validarCuerpo(entrada: unknown): { ok: true; messages: MensajeValido[]; sesionId: string } | { ok: false } {
  const parsed = cuerpo.safeParse(entrada);
  if (!parsed.success) return { ok: false };
  return {
    ok: true,
    messages: parsed.data.messages,
    sesionId: parsed.data.sesionId ?? "",
  };
}

export const CUPO_HORA = 60;

export function cupoSuperado(turnosEnLaHora: number): boolean {
  return turnosEnLaHora >= CUPO_HORA;
}
