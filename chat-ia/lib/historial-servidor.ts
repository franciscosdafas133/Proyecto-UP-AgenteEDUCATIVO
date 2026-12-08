import type { Conversation, Message } from "@/lib/types";

export interface SesionGuardada {
  id: string;
  inicio: string;
}

export interface TurnoGuardado {
  id: string;
  sesion_id: string;
  rol: string;
  texto_anonimizado: string | null;
  creado: string;
  pregunta_id: string | null;
  valoracion: number | null;
}

function tiempo(fecha: string): number {
  const valor = Date.parse(fecha);
  return Number.isFinite(valor) ? valor : 0;
}

function titulo(texto: string): string {
  return texto.slice(0, 40) + (texto.length > 40 ? "…" : "");
}

/** Arma las conversaciones del alumno con lo que guardó el servidor (texto anonimizado). */
export function conversacionesDelServidor(sesiones: SesionGuardada[], turnos: TurnoGuardado[]): Conversation[] {
  const porSesion = new Map<string, TurnoGuardado[]>();
  for (const turno of turnos) {
    const lista = porSesion.get(turno.sesion_id) ?? [];
    lista.push(turno);
    porSesion.set(turno.sesion_id, lista);
  }
  const salida: Conversation[] = [];
  for (const sesion of sesiones) {
    const filas = [...(porSesion.get(sesion.id) ?? [])].sort(
      (a, b) => tiempo(a.creado) - tiempo(b.creado) || a.id.localeCompare(b.id),
    );
    // Cada pregunta con su respuesta. Si se regeneró, queda la última respuesta.
    const pares: { pregunta: TurnoGuardado; respuesta?: TurnoGuardado }[] = [];
    const indice = new Map<string, number>();
    for (const fila of filas) {
      if (fila.rol === "user") {
        indice.set(fila.id, pares.length);
        pares.push({ pregunta: fila });
      } else if (fila.rol === "assistant") {
        // Las filas viejas no traen pregunta_id: van con la pregunta anterior.
        const posicion = fila.pregunta_id ? indice.get(fila.pregunta_id) : pares.length - 1;
        if (posicion !== undefined && posicion >= 0) pares[posicion].respuesta = fila;
      }
    }
    const messages: Message[] = [];
    for (const { pregunta, respuesta } of pares) {
      messages.push({
        id: pregunta.id,
        role: "user",
        content: pregunta.texto_anonimizado ?? "",
        createdAt: tiempo(pregunta.creado),
        turnoId: pregunta.id,
      });
      if (respuesta) {
        messages.push({
          id: respuesta.id,
          role: "assistant",
          content: respuesta.texto_anonimizado ?? "",
          createdAt: tiempo(respuesta.creado),
          // El 👍/👎 se guarda en el turno del alumno, pero se muestra en la respuesta.
          ...(pregunta.valoracion === 1 || pregunta.valoracion === -1 ? { valoracion: pregunta.valoracion } : {}),
        });
      }
    }
    const primera = messages.find((m) => m.role === "user");
    if (!primera) continue;
    salida.push({
      id: sesion.id,
      title: titulo(primera.content),
      messages,
      updatedAt: Math.max(tiempo(sesion.inicio), ...messages.map((m) => m.createdAt)),
      sesionId: sesion.id,
    });
  }
  return salida;
}

function completos(conversacion: Conversation): number {
  return conversacion.messages.filter((m) => m.interrumpido !== true && m.content !== "").length;
}

/**
 * Junta lo del navegador con lo del servidor. La copia local gana si está al día
 * (tiene el texto original, sin anonimizar); si le faltan mensajes, se usa la del servidor.
 * Devuelve la lista y las conversaciones que cambiaron, para guardarlas en el navegador.
 */
export function fusionarHistorial(
  local: Conversation[],
  servidor: Conversation[],
): { lista: Conversation[]; cambiadas: Conversation[] } {
  const porSesion = new Map(local.filter((c) => c.sesionId).map((c) => [c.sesionId!, c]));
  const cambiadas: Conversation[] = [];
  const reemplazos = new Map<string, Conversation>();
  for (const remota of servidor) {
    const propia = porSesion.get(remota.sesionId!);
    if (propia && completos(propia) >= completos(remota)) continue;
    const fila = propia ? { ...remota, id: propia.id, title: propia.title } : remota;
    if (propia) reemplazos.set(propia.id, fila);
    cambiadas.push(fila);
  }
  if (!cambiadas.length) return { lista: local, cambiadas };
  const nuevas = cambiadas.filter((c) => !reemplazos.has(c.id));
  return {
    lista: [...local.map((c) => reemplazos.get(c.id) ?? c), ...nuevas],
    cambiadas,
  };
}
