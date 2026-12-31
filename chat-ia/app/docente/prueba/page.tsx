import type { Metadata } from "next";
import { redirect } from "next/navigation";
import RevisarPrueba from "@/components/docente/RevisarPrueba";
import { leerContenido, leerRevision } from "@/lib/prueba-revision-servidor";
import { createClient } from "@/lib/supabase/server";

export const metadata: Metadata = { title: "Revisar la prueba de entrada · EDÜKA" };

// La docente ve la prueba tal como la verán sus alumnos y deja su revisión. Trae las claves: solo entra una docente.
export default async function RevisarPruebaPage() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase.from("perfiles").select("rol").eq("user_id", user.id).maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");
  const [contenido, revision] = await Promise.all([leerContenido(), leerRevision()]);
  return <RevisarPrueba contenido={contenido} revision={revision ?? {}} sinGuardar={revision === null} />;
}
