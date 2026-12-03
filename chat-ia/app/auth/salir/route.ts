import { redirigir } from "@/lib/redirigir";
import { createClient } from "@/lib/supabase/server";

export async function POST() {
  const supabase = await createClient();
  await supabase.auth.signOut();
  return redirigir("/login", 303);
}
