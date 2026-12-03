import { redirect } from "next/navigation";
import Chat from "@/components/Chat";
import { obtenerPerfil } from "@/lib/perfil";

export default async function Home() {
  const { user, perfil } = await obtenerPerfil();
  if (!user) redirect("/login");
  if (perfil?.rol === "docente") redirect("/docente");
  return <Chat usuarioId={user.id} />;
}
