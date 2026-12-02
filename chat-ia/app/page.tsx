import { redirect } from "next/navigation";
import Chat from "@/components/Chat";
import Consentimiento from "@/components/Consentimiento";
import { obtenerPerfil, VERSION_AVISO } from "@/lib/perfil";

export default async function Home() {
  const { user, perfil } = await obtenerPerfil();
  if (!user) redirect("/login");
  if (perfil?.rol === "docente") redirect("/docente");
  const avisoVigente = perfil?.consentimiento_en && perfil.consentimiento_version === VERSION_AVISO;
  if (!avisoVigente) return <Consentimiento usuarioId={user.id} />;
  return <Chat usuarioId={user.id} />;
}
