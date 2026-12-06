import { NextResponse } from "next/server";
import { avisoVigente } from "@/lib/aviso";
import { VERSION_AVISO } from "@/lib/perfil";
import { createClient } from "@/lib/supabase/server";

const NO_SE_PUDO = "No se pudo registrar el aviso. Inténtalo de nuevo.";

function json(cuerpo: unknown, status = 200) {
  return NextResponse.json(cuerpo, { status, headers: { "Cache-Control": "no-store" } });
}

export async function POST() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "Entra con tu correo de la universidad." }, 401);
  const { data: filas, error } = await supabase
    .from("perfiles")
    .update({
      consentimiento_en: new Date().toISOString(),
      consentimiento_version: VERSION_AVISO,
    })
    .eq("user_id", user.id)
    .or(`consentimiento_en.is.null,consentimiento_version.is.null,consentimiento_version.neq.${VERSION_AVISO}`)
    .select("user_id");
  if (error) {
    console.error("consentimiento", error.code);
    return json({ error: NO_SE_PUDO }, 500);
  }
  if (filas && filas.length > 0) return json({ ok: true });

  // No cambió ninguna fila: o el perfil ya tenía la versión vigente, o no existe.
  const { data: perfil, error: errorPerfil } = await supabase
    .from("perfiles")
    .select("consentimiento_en, consentimiento_version")
    .eq("user_id", user.id)
    .maybeSingle();
  if (errorPerfil) {
    console.error("consentimiento perfil", errorPerfil.code);
    return json({ error: NO_SE_PUDO }, 500);
  }
  if (!perfil) return json({ error: "Tu cuenta no tiene perfil en Pluma. Escribe a tu docente para que lo revise." }, 409);
  if (avisoVigente(perfil)) return json({ ok: true });
  return json({ error: NO_SE_PUDO }, 500);
}
