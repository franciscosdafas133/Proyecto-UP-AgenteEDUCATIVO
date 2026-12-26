import { isAuthSessionMissingError } from "@supabase/supabase-js";
import { NextResponse } from "next/server";
import { GALLETA_BOTON, GALLETA_FECHA, GALLETA_FRANJA, GALLETA_PROPIA } from "@/lib/probador";
import { conLimite, GALLETA } from "@/lib/probador-servidor";
import { redirigir } from "@/lib/redirigir";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  const { data: { user }, error: sinUsuario } = await supabase.auth.getUser();
  // Un formulario de otro sitio llega sin galletas: aquí no hay nada que cerrar, y sin su franja una cuenta simulada parecería la propia.
  if (isAuthSessionMissingError(sinUsuario)) return redirigir("/login", 303);
  // Varias personas pueden usar a la vez la misma cuenta simulada: solo sale este navegador.
  const perfil = user && await conLimite(supabase.from("perfiles").select("es_demo").eq("user_id", user.id).maybeSingle());
  const { error } = await supabase.auth.signOut({ scope: perfil?.data?.es_demo ? "local" : "global" });
  // Sin respuesta de Supabase se cierra al menos este navegador: sin su franja, una cuenta simulada parecería la propia.
  if (error) await supabase.auth.signOut({ scope: "local" });
  const respuesta = new NextResponse(null, redirigir("/login", 303));
  // Desde una cuenta simulada, la sesión propia no se revoca en Supabase: basta con que este navegador la pierda.
  for (const nombre of [GALLETA_PROPIA, GALLETA_FRANJA, GALLETA_BOTON, GALLETA_FECHA]) {
    // Con «expires»: Next pierde un Max-Age=0 al juntar estas galletas con las que borra Supabase.
    respuesta.cookies.set(nombre, "", { ...GALLETA, maxAge: 0, expires: new Date(0) });
  }
  return respuesta;
}
