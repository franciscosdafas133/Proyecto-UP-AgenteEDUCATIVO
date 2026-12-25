import { NextResponse } from "next/server";
import { GALLETA_BOTON, GALLETA_FRANJA, GALLETA_PROPIA } from "@/lib/probador";
import { GALLETA } from "@/lib/probador-servidor";
import { redirigir } from "@/lib/redirigir";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut();
  // Sin respuesta de Supabase se cierra al menos este navegador: sin su franja, una cuenta simulada parecería la propia.
  if (error) await supabase.auth.signOut({ scope: "local" });
  const respuesta = new NextResponse(null, redirigir("/login", 303));
  // Desde una cuenta simulada, la sesión propia no se revoca en Supabase: basta con que este navegador la pierda.
  for (const nombre of [GALLETA_PROPIA, GALLETA_FRANJA, GALLETA_BOTON]) {
    // Con «expires»: Next pierde un Max-Age=0 al juntar estas galletas con las que borra Supabase.
    respuesta.cookies.set(nombre, "", { ...GALLETA, maxAge: 0, expires: new Date(0) });
  }
  return respuesta;
}
