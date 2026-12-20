import { correoUp } from "@/lib/correo";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { createClient } from "@/lib/supabase/server";

export const runtime = "nodejs";

export async function POST(req: Request) {
  if (process.env.CONFIRMAR_CORREO !== "1") {
    return new Response("La confirmación de correo no está activa", { status: 409 });
  }
  const leido = await leerJsonAcotado(req, 4 * 1024);
  if (!leido.ok) return new Response(leido.status === 413 ? DEMASIADO_GRANDE : "Cuerpo inválido", { status: leido.status === 413 ? 413 : 400 });
  const body = leido.body;
  const email = typeof body === "object" && body && "email" in body ? String(body.email) : "";
  if (!correoUp(email)) return new Response("Correo no admitido", { status: 400 });
  const supabase = await createClient();
  const { error } = await supabase.auth.resend({ type: "signup", email: email.trim().toLowerCase() });
  if (error) {
    console.error("reenviar", error.code);
    return new Response("No se pudo reenviar", { status: 500 });
  }
  return new Response(null, { status: 204 });
}
