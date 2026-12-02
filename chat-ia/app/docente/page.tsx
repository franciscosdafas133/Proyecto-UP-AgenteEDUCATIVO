import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

type Fila = { semana: string; tema: string; turnos: number; alumnos: number };

export default async function Docente() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");

  const { data, error } = await supabase.rpc("metricas_docente", { semanas: 12 });
  const filas = (error ? [] : (data ?? [])) as Fila[];
  const porSemana = new Map<string, Fila[]>();
  for (const fila of filas) {
    const lista = porSemana.get(fila.semana) ?? [];
    lista.push(fila);
    porSemana.set(fila.semana, lista);
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-2xl font-semibold">Dificultades del curso</h1>
      <p className="mt-2 text-sm text-zinc-500">
        Totales de las últimas 12 semanas, en hora de Lima. Un grupo solo aparece si tiene al menos 5 alumnos.
        No se muestra el texto de nadie. Las cuentas docente y de demostración no entran.
      </p>
      {[...porSemana.entries()].map(([semana, temas]) => (
        <section key={semana} className="mt-8">
          <h2 className="font-medium">{semana}</h2>
          <ul className="mt-2 space-y-1 text-sm">
            {temas.map((fila) => (
              <li key={`${semana}-${fila.tema}`}>
                {fila.tema}: {fila.turnos} turnos, {fila.alumnos} alumnos
              </li>
            ))}
          </ul>
        </section>
      ))}
      {filas.length === 0 && <p className="mt-8 text-sm text-zinc-500">Todavía no hay un grupo con suficientes alumnos.</p>}
    </main>
  );
}
