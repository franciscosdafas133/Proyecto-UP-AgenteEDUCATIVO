import { redirect } from "next/navigation";

// El quiz vive dentro del chat: los enlaces antiguos a /quiz abren el chat con el quiz.
export default async function QuizPage({ searchParams }: { searchParams: Promise<{ pedir?: string; id?: string }> }) {
  const { pedir, id } = await searchParams;
  const destino = new URLSearchParams();
  if (typeof id === "string" && id) destino.set("quizId", id);
  else destino.set("quiz", typeof pedir === "string" ? pedir.slice(0, 300) : "");
  redirect(`/?${destino}`);
}
