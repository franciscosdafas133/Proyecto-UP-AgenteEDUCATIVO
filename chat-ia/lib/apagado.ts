import "server-only";

// Interruptor de mantenimiento (T21). PLUMA_APAGADO lista las funciones en pausa,
// separadas por coma: chat, foto, practica, quiz, o «todo» para las cuatro.
// No distingue mayúsculas y admite espacios: «Chat, Quiz» apaga el chat y el quiz.
// Vacía o sin definir, todo funciona.
//
// Se lee en cada pedido (no en el build): en Render basta con cambiar la variable en
// Environment y reiniciar el servicio. Ver chat-ia/README.md, «Pausar una función».
//
// La comprobación va al inicio de cada ruta: antes de leer el cuerpo, de gastar cupo
// (reservar_uso / reservar_uso_ruta), de tomar un turno de concurrencia y de llamar al motor.

export type Funcion = "chat" | "foto" | "practica" | "quiz";

const FUNCIONES: readonly Funcion[] = ["chat", "foto", "practica", "quiz"];

export const EN_PAUSA = "Esta función está en pausa por mantenimiento. Intenta más tarde.";

export function funcionesApagadas(valor = process.env.PLUMA_APAGADO): Set<Funcion> {
  const pedidas = (valor ?? "").split(",").map((parte) => parte.trim().toLowerCase()).filter(Boolean);
  if (pedidas.includes("todo")) return new Set(FUNCIONES);
  return new Set(FUNCIONES.filter((funcion) => pedidas.includes(funcion)));
}

export function estaApagada(funcion: Funcion): boolean {
  return funcionesApagadas().has(funcion);
}

/** 503 si la función está en pausa; null si sigue activa. El chat responde texto; el resto, JSON. */
export function respuestaApagada(funcion: Funcion): Response | null {
  if (!estaApagada(funcion)) return null;
  const cabeceras = { "Cache-Control": "no-store", "Retry-After": "600" };
  if (funcion === "chat") {
    return new Response(EN_PAUSA, { status: 503, headers: { ...cabeceras, "Content-Type": "text/plain; charset=utf-8" } });
  }
  return Response.json({ error: EN_PAUSA }, { status: 503, headers: cabeceras });
}
