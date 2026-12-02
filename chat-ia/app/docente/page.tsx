import Link from "next/link";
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
  sesion_id: string;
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
    .select("id, sesion_id, rol, texto_anonimizado, creado, etiquetas(tipo_error, resuelto, fuera_material, temas(unidad, tema))")
    .gte("creado", desde.toISOString())
    .order("creado", { ascending: false })
    .limit(500);
  const turnos = (data ?? []) as Turno[];
  const deAlumno = turnos.filter((t) => t.rol === "user");

  const porSemana = new Map<string, Map<string, number>>();
  const errores = new Map<string, { total: number; resueltos: number }>();
  let fuera = 0;
  for (const turno of deAlumno) {
    const etiqueta = una(turno.etiquetas);
    const tema = una(etiqueta?.temas ?? null);
    const nombre = tema ? `${tema.unidad} · ${tema.tema}` : "Sin etiquetar";
    const clave = semana(turno.creado);
    const bolsa = porSemana.get(clave) ?? new Map<string, number>();
    bolsa.set(nombre, (bolsa.get(nombre) ?? 0) + 1);
    porSemana.set(clave, bolsa);
    if (etiqueta?.fuera_material) fuera += 1;
    if (etiqueta?.tipo_error) {
      const fila = errores.get(etiqueta.tipo_error) ?? { total: 0, resueltos: 0 };
      fila.total += 1;
      if (etiqueta.resuelto) fila.resueltos += 1;
      errores.set(etiqueta.tipo_error, fila);
    }
  }

  const sesiones = new Map<string, Turno[]>();
  for (const turno of [...turnos].reverse()) {
    const lista = sesiones.get(turno.sesion_id) ?? [];
    if (lista.length < 6) lista.push(turno);
    sesiones.set(turno.sesion_id, lista);
  }
  const ejemplos = [...sesiones.values()].slice(0, 5);

  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dificultades del curso</h1>
        <Link href="/" className="text-sm text-indigo-600">Volver al chat</Link>
      </div>
      <p className="mt-2 text-sm text-zinc-500">
        Últimas 12 semanas. Los ejemplos no muestran correo ni código.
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
        {porSemana.size === 0 && <p className="mt-2 text-sm text-zinc-500">Todavía no hay turnos.</p>}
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
        <p className="mt-3 text-sm">Preguntas fuera del manual: {fuera}</p>
      </section>

      <section className="mt-8">
        <h2 className="font-medium">Ejemplos anonimizados</h2>
        {ejemplos.map((lista, i) => (
          <article key={i} className="mt-4 rounded-xl border border-zinc-200 p-4 text-sm dark:border-zinc-800">
            {lista.map((turno) => (
              <p key={turno.id} className="mt-2 whitespace-pre-wrap">
                <span className="text-zinc-500">{turno.rol === "user" ? "Estudiante" : "Pluma"}: </span>
                {turno.texto_anonimizado}
              </p>
            ))}
          </article>
        ))}
      </section>
    </main>
  );
}
