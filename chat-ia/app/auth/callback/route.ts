import { cookies } from "next/headers";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import { redirigir } from "@/lib/redirigir";
import { accesoPruebas, borrarPropia } from "@/lib/probador-servidor";
import { siguienteSeguro } from "@/lib/siguiente";
import { correoUp } from "@/lib/correo";
import { createClient } from "@/lib/supabase/server";

function falloDeAlta(parametros: URLSearchParams): boolean {
  // GoTrue responde lo mismo si solo_correo_up rechaza el correo que si falla otra parte del alta,
  // y no dice qué cuenta era: el aviso tiene que servir para los dos casos.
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
    return redirigir(falloDeAlta(parametros) ? "/login?error=alta" : "/login?error=acceso");
  }
  const code = parametros.get("code");
  if (!code) return redirigir("/login?error=codigo");
  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return redirigir("/login?error=acceso");
  // Entró otra vez con Google: la sesión que quedó guardada al probar ya no hace falta.
  await borrarPropia();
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
  const pedido = parametros.get("next") ?? (await cookies()).get(GALLETA_DESTINO)?.value ?? null;
  const siguiente = siguienteSeguro(pedido);
  const docente = perfil?.rol === "docente";
  // Una docente puede ser también del equipo: esas páginas comprueban el permiso y devuelven al inicio a quien no lo tiene.
  if (docente ? /^\/(desarrollador|pruebas)(?=[?]|$)/.test(siguiente) : siguiente !== "/") return redirigir(siguiente);
  if (await accesoPruebas() === "probador") return redirigir("/pruebas");
  return redirigir(docente ? "/docente" : "/");
}
