export type Role = "user" | "assistant";

export type TipoAdjunto = "imagen" | "pdf" | "documento" | "texto";

export interface AdjuntoMensaje {
  nombre: string;
  tipo: TipoAdjunto;
  tamano?: number;
  /** URL efímera en sesión (`blob:`) para miniatura; nunca se guarda en localStorage. */
  previewUrl?: string;
}

export interface Message {
  id: string;
  role: Role;
  content: string;
  createdAt: number;
  interrumpido?: boolean;
  turnoId?: string;
  // Id estable del intento: el reintento lo reenvía y el servidor no duplica la pregunta.
  solicitudId?: string;
  // Solo en respuestas de EDÜKA: 👍 (1) o 👎 (-1) del alumno.
  valoracion?: 1 | -1;
  // Metadatos livianos del archivo adjuntado por el alumno (sin base64).
  adjunto?: AdjuntoMensaje;
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  updatedAt: number;
  sesionId?: string;
}

export const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2) + Date.now().toString(36);
