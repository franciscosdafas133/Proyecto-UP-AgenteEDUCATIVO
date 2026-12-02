import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

export const VERSION_AVISO = "2026-12-02";

export async function POST() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new NextResponse("Entra con tu correo", { status: 401 });
    const { error } = await supabase
      .from("perfiles")
      .update({
        consentimiento_en: new Date().toISOString(),
        consentimiento_version: VERSION_AVISO,
      })
      .eq("user_id", user.id)
      .or(`consentimiento_en.is.null,consentimiento_version.is.null,consentimiento_version.neq.${VERSION_AVISO}`);
  if (error) return new NextResponse("No se pudo registrar el aviso", { status: 400 });
  return NextResponse.json({ ok: true });
}
