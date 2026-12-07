import { VERSION_AVISO } from "@/lib/perfil";
import type { createClient } from "@/lib/supabase/server";

type Cliente = Awaited<ReturnType<typeof createClient>>;
type PerfilAviso = {
  rol?: string | null;
  consentimiento_en?: string | null;
  consentimiento_version?: string | null;
} | null | undefined;

// El docente no ve el aviso; el alumno (también la demo, DEC-09) necesita la versión vigente.
export function avisoVigente(perfil: PerfilAviso) {
  if (perfil?.rol === "docente") return true;
  return Boolean(perfil?.consentimiento_en) && perfil?.consentimiento_version === VERSION_AVISO;
}

// Guardia de servidor: antes de llamar al motor o guardar contenido.
// Devuelve la respuesta de rechazo, o null si la cuenta aceptó el aviso vigente.
export async function exigirAviso(supabase: Cliente, userId: string): Promise<Response | null> {
  const { data: perfil, error } = await supabase
    .from("perfiles")
    .select("rol, consentimiento_en, consentimiento_version")
    .eq("user_id", userId)
    .maybeSingle();
  if (error) {
    console.error("aviso perfil", error.code);
    return Response.json({ error: "No pude comprobar tu cuenta. Inténtalo otra vez." }, { status: 503, headers: { "Cache-Control": "no-store" } });
  }
  if (avisoVigente(perfil)) return null;
  return Response.json({ error: "aviso" }, { status: 403, headers: { "Cache-Control": "no-store" } });
}
