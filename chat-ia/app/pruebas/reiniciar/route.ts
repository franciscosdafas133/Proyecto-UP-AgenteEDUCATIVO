import { reiniciar } from "@/lib/probador-servidor";
import { redirigir } from "@/lib/redirigir";

/** Borra lo que hizo un alumno simulado, o los 6. La base comprueba quién lo pide y a quién. */
export async function POST(request: Request) {
  const cual = (await request.formData().catch(() => null))?.get("cuenta");
  if (typeof cual !== "string" || !/^([1-6]|todos)$/.test(cual)) return redirigir("/pruebas", 303);
  const listo = await reiniciar(cual === "todos" ? "todos" : Number(cual));
  return redirigir(`/pruebas?aviso=${listo ? "listo" : "reiniciar"}`, 303);
}

/** Quien pulsó el botón con la sesión vencida vuelve aquí después de entrar. */
export const GET = () => redirigir("/pruebas");
