import { correoUp } from "@/lib/correo";
import { createClient } from "@/lib/supabase/server";

export const runtime = "nodejs";

export async function POST(req: Request) {
  if (process.env.CONFIRMAR_CORREO !== "1") {
    return new Response("La confirmación de correo no está activa", { status: 409 });
  }
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return new Response("Cuerpo inválido", { status: 400 });
  }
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
