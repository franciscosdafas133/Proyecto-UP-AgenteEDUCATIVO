import type { Metadata } from "next";
import { redirect } from "next/navigation";
import Consentimiento from "@/components/Consentimiento";
import PruebaEntrada from "@/components/PruebaEntrada";
import { avisoVigente } from "@/lib/aviso";
import { obtenerPerfil } from "@/lib/perfil";

export const metadata: Metadata = { title: "Prueba · EDÜKA" };

// La dirección y el código los da el docente en el aula: ningún botón de EDÜKA lleva aquí.
// La cuenta docente también entra, como ensayo.
export default async function PruebaPage() {
  const { user, perfil } = await obtenerPerfil();
  if (!user) redirect("/login");
  if (!avisoVigente(perfil)) return <Consentimiento />;
  return <PruebaEntrada />;
}
