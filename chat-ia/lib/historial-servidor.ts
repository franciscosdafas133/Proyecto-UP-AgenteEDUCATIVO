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

interface TurnoRemoto {
  indice: number;
  turnoId?: string;
  valoracion?: 1 | -1;
  tieneRespuesta: boolean;
  respuestaTexto: string;
}

function turnosDe(mensajes: Message[]): TurnoRemoto[] {
  const pares: TurnoRemoto[] = [];
  for (let i = 0; i < mensajes.length; i += 1) {
    const actual = mensajes[i];
    if (actual.role !== "user") continue;
    const siguiente = mensajes[i + 1];
    const tieneRespuesta = siguiente?.role === "assistant" && siguiente.interrumpido !== true && siguiente.content.trim() !== "";
    pares.push({
      indice: pares.length,
      turnoId: actual.turnoId,
      valoracion: tieneRespuesta ? siguiente.valoracion : undefined,
      tieneRespuesta,
      respuestaTexto: tieneRespuesta ? siguiente.content.trim() : "",
    });
  }
  return pares;
}

/**
 * Cuando la copia local se mantiene (para conservar el texto original sin anonimizar),
 * completa los turnoId faltantes y sincroniza la valoración desde el servidor.
 */
function sincronizarConServidor(
  propia: Conversation,
  remota: Conversation,
  omitirValoracion?: ReadonlySet<string>,
): Conversation | null {
  const paresRemotos = turnosDe(remota.messages);
  if (!paresRemotos.length) return null;
  const porTurno = new Map<string, TurnoRemoto>();
  for (const par of paresRemotos) {
    if (par.turnoId) porTurno.set(par.turnoId, par);
  }
  const usados = new Set<string>();
  for (const m of propia.messages) {
    if (m.role === "user" && m.turnoId) usados.add(m.turnoId);
  }

  let cambio = false;
  let cursorRemoto = 0;
  let turnoAsociado: TurnoRemoto | undefined;

  const messages = propia.messages.map((m, i) => {
    if (m.role === "user") {
      let par: TurnoRemoto | undefined;
      if (m.turnoId) {
        par = porTurno.get(m.turnoId);
      } else if (m.solicitudId) {
        // /api/chat usa solicitudId como id del turno: si no aparece en el servidor, no se guardó.
        if (!usados.has(m.solicitudId)) par = porTurno.get(m.solicitudId);
      } else {
        // Mensajes antiguos sin ids: solo emparejar si la respuesta local completa coincide con una remota libre.
        const siguiente = propia.messages[i + 1];
        const respuestaLocal = siguiente?.role === "assistant" && siguiente.interrumpido !== true
          ? siguiente.content.trim()
          : "";
        if (respuestaLocal) {
          for (let j = cursorRemoto; j < paresRemotos.length; j += 1) {
            const candidato = paresRemotos[j];
            if (candidato.turnoId && usados.has(candidato.turnoId)) continue;
            if (!candidato.tieneRespuesta || candidato.respuestaTexto !== respuestaLocal) continue;
            par = candidato;
            break;
          }
        }
      }
      if (par) cursorRemoto = Math.max(cursorRemoto, par.indice + 1);
      turnoAsociado = par;
      if (!m.turnoId && par?.turnoId) {
        usados.add(par.turnoId);
        cambio = true;
        return { ...m, turnoId: par.turnoId };
      }
      return m;
    }

    const par = turnoAsociado;
    turnoAsociado = undefined;
    if (!par || !par.tieneRespuesta || m.interrumpido === true || m.content === "") return m;
    if (omitirValoracion?.has(m.id)) return m;
    if (m.valoracion === par.valoracion) return m;
    cambio = true;
    if (par.valoracion === undefined) {
      const { valoracion: _omit, ...resto } = m;
      return resto;
    }
    return { ...m, valoracion: par.valoracion };
  });

  return cambio ? { ...propia, messages } : null;
}

/**
 * Al reemplazar una conversación local incompleta por la del servidor, conserva los votos
 * locales recientes (omitirValoracion) emparejados por turnoId/solicitudId para no pisarlos.
 */
function conservarValoracionesLocales(
  propia: Conversation,
  remota: Conversation,
  omitirValoracion?: ReadonlySet<string>,
): Conversation {
  if (!omitirValoracion?.size) return { ...remota, id: propia.id, title: propia.title };
  const locales = new Map<string, 1 | -1 | undefined>();
  for (let i = 0; i < propia.messages.length; i += 1) {
    const m = propia.messages[i];
    if (m.role !== "assistant" || !omitirValoracion.has(m.id)) continue;
    const previa = propia.messages[i - 1];
    const clave = previa?.role === "user" ? (previa.turnoId ?? previa.solicitudId) : undefined;
    if (clave) locales.set(clave, m.valoracion);
  }
  if (!locales.size) return { ...remota, id: propia.id, title: propia.title };
  let turnoActual: string | undefined;
  const messages = remota.messages.map((m) => {
    if (m.role === "user") {
      turnoActual = m.turnoId;
      return m;
    }
    const clave = turnoActual;
    turnoActual = undefined;
    if (!clave || !locales.has(clave)) return m;
    const valorLocal = locales.get(clave);
    if (valorLocal === undefined) {
      const { valoracion: _omit, ...resto } = m;
      return resto;
    }
    return { ...m, valoracion: valorLocal };
  });
  return { ...remota, id: propia.id, title: propia.title, messages };
}

/**
 * Junta lo del navegador con lo del servidor. La copia local gana si está al día
 * (tiene el texto original, sin anonimizar), pero completa turnoId y sincroniza valoraciones;
 * si le faltan mensajes, se usa la del servidor.
 * Devuelve la lista y las conversaciones que cambiaron, para guardarlas en el navegador.
 */
export function fusionarHistorial(
  local: Conversation[],
  servidor: Conversation[],
  omitirValoracion?: ReadonlySet<string>,
): { lista: Conversation[]; cambiadas: Conversation[] } {
  const porSesion = new Map(local.filter((c) => c.sesionId).map((c) => [c.sesionId!, c]));
  const cambiadas: Conversation[] = [];
  const reemplazos = new Map<string, Conversation>();
  for (const remota of servidor) {
    const propia = porSesion.get(remota.sesionId!);
    if (propia && completos(propia) >= completos(remota)) {
      const sincronizada = sincronizarConServidor(propia, remota, omitirValoracion);
      if (!sincronizada) continue;
      reemplazos.set(propia.id, sincronizada);
      cambiadas.push(sincronizada);
      continue;
    }
    const fila = propia ? conservarValoracionesLocales(propia, remota, omitirValoracion) : remota;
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
