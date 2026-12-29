import type { EstadoQuiz } from "./quiz-practico";

export const QUIZ_CAMBIADO = "Este quiz cambió en otra pestaña. Ábrelo de nuevo.";

/** Ya se eligió el tiempo (también en pausa) y todavía no se entrega. */
export function quizEnCurso({ restante, entregado, resultados }: Pick<EstadoQuiz, "restante" | "entregado" | "resultados">) {
  return restante !== null && !entregado && !resultados;
}

// Una clave por cuenta: otro alumno en la misma computadora no la lee. «chat-ia:» se borra al salir.
const clave = (usuarioId: string) => `chat-ia:quiz:${usuarioId}`;

/** Recuerda el quiz abierto en pantalla; null si se cerró. */
export function recordarQuiz(usuarioId: string, id: string | null) {
  try {
    sessionStorage.setItem(clave(usuarioId), id ?? "");
    if (id) localStorage.setItem(clave(usuarioId), id);
    else localStorage.removeItem(clave(usuarioId));
  } catch {}
}

/** Manda lo que hacía esta pestaña; una pestaña nueva (en el celular, Atrás la cierra) sigue con el último abierto. */
export function quizRecordado(usuarioId: string): string | null {
  try {
    return (sessionStorage.getItem(clave(usuarioId)) ?? localStorage.getItem(clave(usuarioId))) || null;
  } catch {
    return null;
  }
}

const claveEnvio = (quizId: string) => `chat-ia:quiz-envio:${quizId}`;

/** Al recargar, la página nueva puede abrir el quiz antes de que llegue este guardado: así lo reconoce como suyo. */
export function dejarEnvio(envio: { id: string }) {
  try { sessionStorage.setItem(claveEnvio(envio.id), JSON.stringify(envio)); } catch {}
}

export function tomarEnvio<T>(quizId: string): T | null {
  try {
    const envio = sessionStorage.getItem(claveEnvio(quizId));
    sessionStorage.removeItem(claveEnvio(quizId));
    return envio && JSON.parse(envio);
  } catch {
    return null;
  }
}
