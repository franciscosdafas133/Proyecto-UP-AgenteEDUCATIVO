import { redirigir } from "@/lib/redirigir";
import { siguienteSeguro } from "@/lib/siguiente";
import { correoUp } from "@/lib/correo";
import { createClient } from "@/lib/supabase/server";

function rechazoDeAlta(parametros: URLSearchParams): boolean {
  // GoTrue responde así cuando el trigger solo_correo_up rechaza el alta.
  const detalle = (parametros.get("error_description") ?? "")
    .replace(/[\u0000-\u001F\u007F]/g, " ")
    .slice(0, 200)
    .toLowerCase();
  if (detalle) console.warn("auth callback:", detalle);
  return detalle.includes("saving new user");
}

export async function GET(request: Request) {
  // Solo se leen los parámetros: el origen de request.url es el interno del servidor.
  const parametros = new URL(request.url).searchParams;
  if (parametros.get("error")) {
    return redirigir(rechazoDeAlta(parametros) ? "/login?error=dominio" : "/login?error=acceso");
  }
  const code = parametros.get("code");
  if (!code) return redirigir("/login?error=codigo");
  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return redirigir("/login?error=acceso");
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return redirigir("/login?error=acceso");
  if (!correoUp(user.email ?? "")) {
    const { error: cierre } = await supabase.auth.signOut();
    if (cierre) console.warn("auth callback: no se pudo cerrar la sesión ajena");
    return redirigir("/login?error=dominio");
  }
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  const destino = perfil?.rol === "docente" ? "/docente" : siguienteSeguro(parametros.get("next"));
  return redirigir(destino);
}
