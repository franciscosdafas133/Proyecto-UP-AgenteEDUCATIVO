import type { Conversation, Message } from "@/lib/types";

function mensajeValido(m: unknown): m is Message {
  if (!m || typeof m !== "object") return false;
  const fila = m as Message;
  return typeof fila.id === "string"
    && (fila.role === "user" || fila.role === "assistant")
    && typeof fila.content === "string"
    && typeof fila.createdAt === "number"
    && (fila.interrumpido === undefined || typeof fila.interrumpido === "boolean")
    && (fila.turnoId === undefined || typeof fila.turnoId === "string")
    && (fila.solicitudId === undefined || typeof fila.solicitudId === "string")
    && (fila.valoracion === undefined || fila.valoracion === 1 || fila.valoracion === -1);
}

export function leerConversaciones(raw: string): Conversation[] {
  try {
    const data: unknown = JSON.parse(raw);
    if (!Array.isArray(data)) return [];
    return data.filter((item): item is Conversation => {
      if (!item || typeof item !== "object") return false;
      const fila = item as Conversation;
      return typeof fila.id === "string"
        && typeof fila.title === "string"
        && typeof fila.updatedAt === "number"
        && (fila.sesionId === undefined || typeof fila.sesionId === "string")
        && Array.isArray(fila.messages)
        && fila.messages.every(mensajeValido);
    });
  } catch {
    return [];
  }
}
