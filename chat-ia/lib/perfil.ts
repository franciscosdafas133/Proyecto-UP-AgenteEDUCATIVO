import { createClient } from "@/lib/supabase/server";

export const VERSION_AVISO = "2026-12-02b";

export async function obtenerPerfil() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return { user: null, perfil: null };
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("consentimiento_en, consentimiento_version, rol, es_demo")
    .eq("user_id", user.id)
    .maybeSingle();
  return { user, perfil };
}
