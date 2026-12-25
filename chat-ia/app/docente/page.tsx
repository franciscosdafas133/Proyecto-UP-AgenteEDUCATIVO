import { redirect } from "next/navigation";
import { Sala } from "@/components/docente/Sala";
import { seleccionarSeccion } from "@/lib/docente-secciones";
import { createClient } from "@/lib/supabase/server";

type Busqueda = { vista?: string; seccion?: string | string[]; alumno?: string; periodo?: string };

export default async function Docente({ searchParams }: { searchParams: Promise<Busqueda> }) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");

  const { seccion: solicitada, ...busqueda } = await searchParams;
  const { data: secciones, error } = await supabase
    .from("secciones").select("id, nombre").order("nombre");
  return (
    <Sala
      ruta="/docente"
      usuario={user.id}
      secciones={secciones ?? []}
      errorSecciones={Boolean(error)}
      seccion={seleccionarSeccion(solicitada, secciones ?? [])}
      busqueda={busqueda}
    />
  );
}
