import { cerrarPropia } from "@/lib/probador-servidor";
import { redirigir } from "@/lib/redirigir";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut();
  // Sin respuesta de Supabase se cierra al menos este navegador: sin su franja, una cuenta simulada parecería la propia.
  if (error) await supabase.auth.signOut({ scope: "local" });
  await cerrarPropia();
  return redirigir("/login", 303);
}
