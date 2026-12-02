import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new NextResponse("Entra con tu correo", { status: 401 });
  const { error } = await supabase.rpc("borrar_mis_datos");
  if (error) return new NextResponse("No se pudieron borrar los datos", { status: 400 });
  return NextResponse.json({ ok: true });
}
