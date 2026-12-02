import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

type Etiqueta = {
  tipo_error: string | null;
  resuelto: boolean | null;
  fuera_material: boolean;
  temas: { unidad: string; tema: string } | { unidad: string; tema: string }[] | null;
};

type Turno = {
  id: string;
  rol: string;
  texto_anonimizado: string | null;
  creado: string;
  etiquetas: Etiqueta | Etiqueta[] | null;
};

function una<T>(valor: T | T[] | null): T | null {
  if (!valor) return null;
  return Array.isArray(valor) ? valor[0] ?? null : valor;
}

function semana(iso: string) {
  const fecha = new Date(iso);
  const inicio = new Date(Date.UTC(fecha.getUTCFullYear(), 0, 1));
  const dias = Math.floor((fecha.getTime() - inicio.getTime()) / 86400000);
  return `${fecha.getUTCFullYear()}-S${String(Math.floor(dias / 7) + 1).padStart(2, "0")}`;
}

function recorte(texto: string | null) {
  const limpio = (texto ?? "").replace(/\s+/g, " ").trim();
  if (limpio.length <= 220) return limpio;
  return `${limpio.slice(0, 220)}…`;
}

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

  const desde = new Date();
  desde.setDate(desde.getDate() - 84);
  const { data } = await supabase
    .from("turnos")
    .select("id, rol, texto_anonimizado, creado, etiquetas(tipo_error, resuelto, fuera_material, temas(unidad, tema)), sesiones!inner(de_docente, de_demo)")
    .eq("sesiones.de_docente", false)
    .eq("sesiones.de_demo", false)
    .gte("creado", desde.toISOString())
    .order("creado", { ascending: false })
    .limit(500);
  const turnos = (data ?? []) as Turno[];
  const preguntas = turnos.filter((t) => t.rol === "user" && t.texto_anonimizado);

  const porSemana = new Map<string, Map<string, number>>();
  const errores = new Map<string, { total: number; resueltos: number }>();
  const vacios: string[] = [];
  for (const turno of preguntas) {
    const etiqueta = una(turno.etiquetas);
    const tema = una(etiqueta?.temas ?? null);
    const nombre = tema ? `${tema.unidad} · ${tema.tema}` : "Sin etiquetar";
    const clave = semana(turno.creado);
    const bolsa = porSemana.get(clave) ?? new Map<string, number>();
    bolsa.set(nombre, (bolsa.get(nombre) ?? 0) + 1);
    porSemana.set(clave, bolsa);
    if (etiqueta?.fuera_material) vacios.push(recorte(turno.texto_anonimizado));
    if (etiqueta?.tipo_error) {
      const fila = errores.get(etiqueta.tipo_error) ?? { total: 0, resueltos: 0 };
      fila.total += 1;
      if (etiqueta.resuelto) fila.resueltos += 1;
      errores.set(etiqueta.tipo_error, fila);
    }
  }

  const ejemplos = preguntas.slice(0, 8).map((turno) => recorte(turno.texto_anonimizado));

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dificultades del curso</h1>
      </div>
      <p className="mt-2 text-sm text-zinc-500">
        Totales de las últimas 12 semanas. No se muestra quién preguntó ni el hilo de una persona.
        Los chats de las cuentas docente y de demostración no entran en estas cifras.
      </p>

      <section className="mt-8">
        <h2 className="font-medium">Temas más consultados</h2>
        {[...porSemana.entries()].map(([clave, temas]) => (
          <div key={clave} className="mt-4">
            <h3 className="text-sm text-zinc-500">{clave}</h3>
            <ul className="mt-1 space-y-1 text-sm">
              {[...temas.entries()].sort((a, b) => b[1] - a[1]).map(([tema, n]) => (
                <li key={tema}>{tema}: {n}</li>
              ))}
            </ul>
          </div>
        ))}
        {porSemana.size === 0 && <p className="mt-2 text-sm text-zinc-500">Todavía no hay preguntas de alumnos.</p>}
      </section>

      <section className="mt-8">
        <h2 className="font-medium">Errores que se repiten</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {[...errores.entries()].sort((a, b) => b[1].total - a[1].total).map(([tipo, fila]) => (
            <li key={tipo}>
              {tipo}: {fila.total}. Resueltos solo con pistas: {fila.resueltos} de {fila.total}.
            </li>
          ))}
        </ul>
        {errores.size === 0 && <p className="mt-2 text-sm text-zinc-500">Aparecen cuando corre el etiquetado de la noche.</p>}
      </section>

      <section className="mt-8">
        <h2 className="font-medium">Preguntas que el material no cubre</h2>
        <ul className="mt-2 space-y-2 text-sm">
          {vacios.slice(0, 8).map((texto, i) => <li key={`${i}-${texto}`}>{texto}</li>)}
        </ul>
        {vacios.length === 0 && <p className="mt-2 text-sm text-zinc-500">Ninguna marcada todavía.</p>}
      </section>

      <section className="mt-8">
        <h2 className="font-medium">Preguntas sueltas, ya anonimizadas</h2>
        <ul className="mt-2 space-y-2 text-sm">
          {ejemplos.map((texto, i) => (
            <li key={`${i}-${texto}`} className="rounded-xl border border-zinc-200 px-4 py-3 dark:border-zinc-800">{texto}</li>
          ))}
        </ul>
      </section>
    </main>
  );
}
