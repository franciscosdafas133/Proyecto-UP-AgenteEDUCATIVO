import { NextResponse } from "next/server";
import { siguienteSeguro } from "@/lib/siguiente";
import { createClient } from "@/lib/supabase/server";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const code = url.searchParams.get("code");
  const next = siguienteSeguro(url.searchParams.get("next"));
  if (!code) return NextResponse.redirect(new URL("/login?error=codigo", url.origin));
  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return NextResponse.redirect(new URL("/login?error=acceso", url.origin));
  return NextResponse.redirect(new URL(next, url.origin));
}
