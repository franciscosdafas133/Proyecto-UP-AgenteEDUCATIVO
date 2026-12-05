import { redirect } from "next/navigation";
import QuizPractico from "@/components/QuizPractico";
import { obtenerPerfil } from "@/lib/perfil";

export default async function QuizPage({ searchParams }: { searchParams: Promise<{ pedir?: string; id?: string }> }) {
  const { user } = await obtenerPerfil();
  if (!user) redirect("/login");
  const { pedir, id } = await searchParams;
  return <QuizPractico pedido={typeof pedir === "string" ? pedir.slice(0, 300) : ""} idInicial={id} />;
}
