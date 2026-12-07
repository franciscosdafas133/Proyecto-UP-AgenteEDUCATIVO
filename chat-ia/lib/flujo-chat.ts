export const NDJSON_CHAT = "application/x-ndjson";

export type EstadoTerminal = "ok" | "error" | "cortado";
export type Persistencia = "guardada" | "fallida";
export type TerminalChat =
  | { tipo: "fin"; estado: "ok"; persistencia: Persistencia }
  | { tipo: "fin"; estado: "error" | "cortado" };

export type EventoChat = TerminalChat | { tipo: "trozo"; texto: string };

export async function* lineasNDJSON(cuerpo: ReadableStream<Uint8Array>) {
  const lector = cuerpo.getReader();
  const decoder = new TextDecoder();
  let pendiente = "";
  try {
    while (true) {
      const { done, value } = await lector.read();
      if (done) break;
      pendiente += decoder.decode(value, { stream: true });
      let corte: number;
      while ((corte = pendiente.indexOf("\n")) >= 0) {
        const linea = pendiente.slice(0, corte).trim();
        pendiente = pendiente.slice(corte + 1);
        if (linea) yield linea;
      }
    }
    pendiente += decoder.decode();
    if (pendiente.trim()) yield pendiente.trim();
  } finally {
    await lector.cancel().catch(() => {});
    lector.releaseLock();
  }
}

export async function leerRespuestaChat(
  cuerpo: ReadableStream<Uint8Array>,
  mostrar: (texto: string) => void,
): Promise<TerminalChat> {
  for await (const linea of lineasNDJSON(cuerpo)) {
    let evento: EventoChat;
    try {
      evento = JSON.parse(linea) as EventoChat;
    } catch {
      return { tipo: "fin", estado: "error" };
    }
    if (evento.tipo === "trozo" && typeof evento.texto === "string") mostrar(evento.texto);
    if (evento.tipo === "fin") {
      if (evento.estado === "error" || evento.estado === "cortado") return evento;
      if (evento.estado === "ok" && (evento.persistencia === "guardada" || evento.persistencia === "fallida")) {
        return evento;
      }
      return { tipo: "fin", estado: "error" };
    }
  }
  return { tipo: "fin", estado: "cortado" };
}

export function puedeValorarRespuesta(interrumpido: boolean | undefined, turnoId: string | undefined): boolean {
  return interrumpido !== true && Boolean(turnoId);
}
