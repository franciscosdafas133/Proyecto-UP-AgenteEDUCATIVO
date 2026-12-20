import type { AdjuntoMensaje, Conversation, Message, TipoAdjunto } from "@/lib/types";

const TIPOS_ADJUNTO = new Set<TipoAdjunto>(["imagen", "pdf", "documento", "texto"]);

function adjuntoValido(a: unknown): a is AdjuntoMensaje {
  if (!a || typeof a !== "object") return false;
  const dato = a as AdjuntoMensaje;
  return typeof dato.nombre === "string"
    && dato.nombre.length > 0
    && TIPOS_ADJUNTO.has(dato.tipo)
    && (dato.tamano === undefined || (typeof dato.tamano === "number" && Number.isFinite(dato.tamano) && dato.tamano >= 0))
    && (dato.previewUrl === undefined || typeof dato.previewUrl === "string");
}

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
    && (fila.valoracion === undefined || fila.valoracion === 1 || fila.valoracion === -1)
    && (fila.adjunto === undefined || adjuntoValido(fila.adjunto));
}

export function leerConversaciones(raw: string): Conversation[] {
  try {
    const data: unknown = JSON.parse(raw);
    return Array.isArray(data) ? data.filter(conversacionValida) : [];
  } catch {
    return [];
  }
}

function conversacionValida(item: unknown): item is Conversation {
  if (!item || typeof item !== "object") return false;
  const fila = item as Conversation;
  return typeof fila.id === "string"
    && typeof fila.title === "string"
    && typeof fila.updatedAt === "number"
    && (fila.sesionId === undefined || typeof fila.sesionId === "string")
    && Array.isArray(fila.messages)
    && fila.messages.every(mensajeValido);
}

export function claveHistorial(usuarioId: string) {
  return `chat-ia:conversations:${usuarioId}`;
}

function claves(storage: Storage, prefijo: string) {
  const lista: string[] = [];
  for (let i = 0; i < storage.length; i++) {
    const clave = storage.key(i);
    if (clave?.startsWith(prefijo)) lista.push(clave);
  }
  return lista;
}

function paraGuardar(conversacion: Conversation): Conversation {
  // No persistir previewUrl (`blob:` o base64) en localStorage; solo metadatos livianos.
  const tieneEfimero = conversacion.messages.some((m) => m.adjunto?.previewUrl !== undefined);
  if (!tieneEfimero) return conversacion;
  return {
    ...conversacion,
    messages: conversacion.messages.map((m) => {
      if (!m.adjunto || m.adjunto.previewUrl === undefined) return m;
      const { previewUrl: _omit, ...limpio } = m.adjunto;
      return { ...m, adjunto: limpio };
    }),
  };
}

export function guardarConversacion(storage: Storage, base: string, conversacion: Conversation) {
  // Una clave por conversación: la escritura no reemplaza el historial de la otra pestaña.
  storage.setItem(`${base}:${conversacion.id}`, JSON.stringify(paraGuardar(conversacion)));
}

export function leerConversacion(storage: Storage, base: string, clave: string): Conversation | null {
  try {
    const fila: unknown = JSON.parse(storage.getItem(clave) ?? "null");
    return conversacionValida(fila) && clave === `${base}:${fila.id}` ? fila : null;
  } catch {
    return null;
  }
}

export function cargarHistorial(storage: Storage, base: string): Conversation[] {
  const anterior = storage.getItem(base);
  const historial = new Map(leerConversaciones(anterior ?? "").map((fila) => [fila.id, fila]));
  for (const clave of claves(storage, `${base}:`)) {
    const fila = leerConversacion(storage, base, clave);
    if (!fila) continue;
    const previa = historial.get(fila.id);
    // La pestaña vieja puede reescribir la clave única después de migrar: se queda el updatedAt mayor.
    if (!previa || fila.updatedAt >= previa.updatedAt) historial.set(fila.id, fila);
  }
  if (anterior !== null) {
    try {
      for (const fila of historial.values()) {
        const guardada = leerConversacion(storage, base, `${base}:${fila.id}`);
        if (!guardada || fila.updatedAt > guardada.updatedAt) guardarConversacion(storage, base, fila);
      }
      storage.removeItem(base);
    } catch {
      // Si falta espacio, la copia anterior sigue disponible.
    }
  }
  return [...historial.values()];
}

export function limpiarHistorial(storage: Storage, base: string) {
  storage.removeItem(base);
  for (const clave of claves(storage, `${base}:`)) storage.removeItem(clave);
}

/** Al salir no queda en el navegador nada del chat (en un equipo compartido lo vería el siguiente). */
export function limpiarDatosLocales(almacenes: Array<Storage | null | undefined>) {
  for (const storage of almacenes) {
    if (!storage) continue;
    try {
      for (const clave of claves(storage, "chat-ia:")) storage.removeItem(clave);
    } catch {}
  }
}

/** Aplica en esta pestaña el cambio que otra pestaña escribió en una sola conversación. */
export function aplicarEventoHistorial(
  lista: Conversation[],
  base: string,
  evento: { key: string | null; storage: Storage },
): { lista: Conversation[]; quitarActiva: string | null } {
  if (evento.key === null) return { lista: [], quitarActiva: null };
  if (!evento.key.startsWith(`${base}:`)) return { lista, quitarActiva: null };
  const id = evento.key.slice(base.length + 1);
  const fila = leerConversacion(evento.storage, base, evento.key);
  const otras = lista.filter((item) => item.id !== id);
  return {
    lista: fila ? [fila, ...otras] : otras,
    quitarActiva: fila ? null : id,
  };
}
