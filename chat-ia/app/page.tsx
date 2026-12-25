import { redirect } from "next/navigation";
import Chat from "@/components/Chat";
import Consentimiento from "@/components/Consentimiento";
import { avisoVigente } from "@/lib/aviso";
import { hoy } from "@/lib/calendario";
import { inicioDe } from "@/lib/inicio";
import { obtenerPerfil } from "@/lib/perfil";

export default async function Home() {
  const { user, perfil } = await obtenerPerfil();
  if (!user) redirect("/login");
  if (perfil?.rol === "docente") redirect("/docente");
  if (!avisoVigente(perfil)) return <Consentimiento />;
  return <Chat usuarioId={user.id} inicio={inicioDe(hoy())} />;
}
