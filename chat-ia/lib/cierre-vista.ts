// Al cambiar de conversación se cierra el quiz o la práctica.
// El id del intento se conserva: quien llama guarda el borrador si ya hay función, y no borra la fila.

export function alCambiarConversacion(estado: {
  quiz: { id?: string } | null;
  practica: unknown;
}) {
  return {
    quiz: null,
    practica: null,
    guardarIntento: estado.quiz !== null,
    intentoId: estado.quiz?.id ?? null,
  };
}
