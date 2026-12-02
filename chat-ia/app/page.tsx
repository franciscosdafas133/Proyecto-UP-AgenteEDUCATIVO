import { redirect } from "next/navigation";
import Chat from "@/components/Chat";
import Consentimiento from "@/components/Consentimiento";
import { createClient } from "@/lib/supabase/server";

export default async function Home() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("consentimiento_en, rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (!perfil?.consentimiento_en) return <Consentimiento />;
  return <Chat docente={perfil.rol === "docente"} />;
}
