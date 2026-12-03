import Link from "next/link";
import { redirect } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { createClient } from "@/lib/supabase/server";

type Conversacion = {
  sesion_id: string;
  alumno: string;
  inicio: string;
  turnos: number;
  preview: string | null;
};

type Turno = {
  rol: string;
  texto: string | null;
  creado: string;
};

const fecha = new Intl.DateTimeFormat("es-PE", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Lima",
});

function hora(valor: string) {
  return fecha.format(new Date(valor));
}

export default async function Docente({
  searchParams,
}: {
  searchParams: Promise<{ sesion?: string }>;
}) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");

  const { sesion } = await searchParams;
  const { data: listaRaw } = await supabase.rpc("conversaciones_docente");
  const lista = (listaRaw ?? []) as Conversacion[];
  const elegida = lista.find((fila) => fila.sesion_id === sesion) ?? lista[0] ?? null;
  const { data: hiloRaw } = elegida
    ? await supabase.rpc("hilo_docente", { p_sesion: elegida.sesion_id })
    : { data: [] };
  const hilo = (hiloRaw ?? []) as Turno[];

  return (
    <div className="flex h-dvh bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <aside className="flex w-[22rem] shrink-0 flex-col border-r border-[#d4e1f7] bg-white">
        <div className="border-b border-[#d4e1f7] px-5 py-5">
          <p
            className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#0061ff]"
            style={{ fontFamily: "var(--font-display)" }}
          >
            Pluma
          </p>
          <h1
            className="mt-1 text-xl font-bold uppercase tracking-wide"
            style={{ fontFamily: "var(--font-display)" }}
          >
            Sala del docente
          </h1>
          <p className="mt-2 text-sm leading-5 text-[#44608f]">
            {lista.length} {lista.length === 1 ? "conversación" : "conversaciones"}. Aquí se lee lo que el alumno escribió y lo que respondió Pluma.
          </p>
        </div>
        <nav className="scroll-thin flex-1 space-y-1 overflow-y-auto p-3">
          {lista.map((fila) => {
            const activa = fila.sesion_id === elegida?.sesion_id;
            return (
              <Link
                key={fila.sesion_id}
                href={`/docente?sesion=${fila.sesion_id}`}
                className={`block rounded-2xl px-3 py-3 transition ${
                  activa ? "bg-[#0061ff] text-white" : "hover:bg-[#e7f0ff]"
                }`}
              >
                <span className="flex items-baseline justify-between gap-3">
                  <span className="truncate text-sm font-semibold">{fila.alumno}</span>
                  <span className={`shrink-0 text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>
                    {fila.turnos}
                  </span>
                </span>
                <span className={`mt-1 block text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>
                  {hora(fila.inicio)}
                </span>
                <span className={`mt-2 line-clamp-2 block text-sm leading-5 ${activa ? "text-white/90" : "text-[#00286b]"}`}>
                  {fila.preview || "Sin texto"}
                </span>
              </Link>
            );
          })}
          {lista.length === 0 && (
            <p className="px-2 py-8 text-sm leading-6 text-[#44608f]">
              Todavía no hay conversaciones guardadas.
            </p>
          )}
        </nav>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-[#d4e1f7] bg-white px-8 py-4">
          <div>
            <p
              className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#0061ff]"
              style={{ fontFamily: "var(--font-display)" }}
            >
              Conversación
            </p>
            <h2 className="text-lg font-semibold">{elegida ? elegida.alumno : "Elige una conversación"}</h2>
          </div>
          {elegida && <p className="text-sm text-[#44608f]">{hora(elegida.inicio)}</p>}
        </header>
        <div className="scroll-thin flex-1 space-y-4 overflow-y-auto px-8 py-8">
          {hilo.map((turno, indice) => {
            const deAlumno = turno.rol === "user";
            return (
              <article key={`${turno.creado}-${indice}`} className={`flex ${deAlumno ? "justify-start" : "justify-end"}`}>
                <div className={`max-w-[40rem] rounded-3xl px-5 py-4 ${
                  deAlumno ? "border border-[#d4e1f7] bg-white shadow-sm" : "bg-[#0e1f45] text-white"
                }`}>
                  <p className={`text-[11px] font-semibold uppercase tracking-[0.14em] ${
                    deAlumno ? "text-[#0061ff]" : "text-[#67e7ff]"
                  }`} style={{ fontFamily: "var(--font-display)" }}>
                    {deAlumno ? "Estudiante" : "Pluma"}
                  </p>
                  {/* Mismo formato que ve el alumno: negritas, listas y tablas, no el markdown crudo. */}
                  <div className="prose-chat mt-2 text-[15px] leading-7">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{turno.texto || "…"}</ReactMarkdown>
                  </div>
                </div>
              </article>
            );
          })}
          {elegida && hilo.length === 0 && (
            <p className="text-sm text-[#44608f]">Esta conversación no tiene turnos visibles.</p>
          )}
        </div>
        <footer className="border-t border-[#d4e1f7] px-8 py-3 text-xs text-[#44608f]">
          Vista del docente. No se puede escribir desde aquí.
        </footer>
      </main>
    </div>
  );
}
