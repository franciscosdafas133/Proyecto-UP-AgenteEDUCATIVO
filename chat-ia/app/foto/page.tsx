import Link from "next/link";
import { redirect } from "next/navigation";
import FotoManuscrita from "@/components/FotoManuscrita";
import { obtenerPerfil } from "@/lib/perfil";
import "@/components/pluma.css";
import "@/components/practica.css";
import "@/components/quiz.css";

export default async function FotoPage() {
  const { user } = await obtenerPerfil();
  if (!user) redirect("/login");
  return <main className="pluma-shell quiz-shell">
    <section className="practica" aria-labelledby="foto-titulo">
      <header className="practica-cab">
        <div><p className="practica-kicker">Pluma Académica</p><h2 id="foto-titulo">Revisar texto a mano</h2></div>
        <Link className="practica-btn" href="/">Volver al chat</Link>
      </header>
      <article className="practica-tarjeta">
        <p>Sube una página escrita a mano. Puedes revisar un párrafo, oraciones o un ejercicio resuelto.</p>
        <FotoManuscrita />
      </article>
    </section>
  </main>;
}
