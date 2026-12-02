export type TurnoPrevio = { rol: string; texto_anonimizado: string | null };

export function armarHistorial(previos: TurnoPrevio[], ultimo: string, regenerar: boolean) {
  const recientes = [...previos].reverse().slice(-19);
  if (regenerar) {
    while (recientes.length && recientes[recientes.length - 1]?.rol === "assistant") recientes.pop();
  }
  const historial = recientes
    .filter((turno) => turno.rol === "user" || turno.rol === "assistant")
    .map((turno) => ({ role: turno.rol as "user" | "assistant", content: turno.texto_anonimizado ?? "" }));
  if (!regenerar) historial.push({ role: "user" as const, content: ultimo });
  return historial;
}
