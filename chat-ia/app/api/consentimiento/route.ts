import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new NextResponse("Entra con tu correo", { status: 401 });
  const { error } = await supabase
    .from("perfiles")
    .update({ consentimiento_en: new Date().toISOString() })
    .eq("user_id", user.id);
  if (error) return new NextResponse(error.message, { status: 400 });
  return NextResponse.json({ ok: true });
}
