import { abrirSimulado, volverAPropia } from "@/lib/probador-servidor";
import { redirigir } from "@/lib/redirigir";

/** Cambia de cuenta. Solo acepta un número: qué cuenta es lo dice la base, que comprueba antes quién lo pide. */
export async function POST(request: Request) {
  const datos = await request.formData().catch(() => null);
  const cual = datos?.get("cuenta");
  if (cual === "propia" || cual === "otro") return redirigir(await volverAPropia(cual === "otro"), 303);
  if (typeof cual !== "string" || !/^[0-6]$/.test(cual)) return redirigir("/pruebas", 303);
  if (!datos?.has("fecha")) return redirigir(await abrirSimulado(Number(cual)), 303);
  const fecha = datos.get("fecha");
  return redirigir(await abrirSimulado(Number(cual), typeof fecha === "string" ? fecha : ""), 303);
}

/** Quien pulsó el botón con la sesión vencida vuelve aquí después de entrar. */
export const GET = () => redirigir("/pruebas");
