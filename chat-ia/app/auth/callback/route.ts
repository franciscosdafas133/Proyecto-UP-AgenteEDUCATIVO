import { redirigir } from "@/lib/redirigir";
import { siguienteSeguro } from "@/lib/siguiente";
import { createClient } from "@/lib/supabase/server";

export async function GET(request: Request) {
  // Solo se leen los parámetros: el origen de request.url es el interno del servidor.
  const parametros = new URL(request.url).searchParams;
  const code = parametros.get("code");
  if (!code) return redirigir("/login?error=codigo");
  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return redirigir("/login?error=acceso");
  return redirigir(siguienteSeguro(parametros.get("next")));
}
