import Link from "next/link";
import { redirect } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { PanelFotos, PanelQuizzes } from "@/components/docente/PanelFormatos";
import { armarPractica, type FilaEvento } from "@/lib/practica-panel";
import { armarPanel, consultas, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import { createClient } from "@/lib/supabase/server";
import { temaPorId } from "@/lib/temas";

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

type Parametros = { sesion?: string; vista?: string; tema?: string; demo?: string };

const DIAS = 120;

const fecha = new Intl.DateTimeFormat("es-PE", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Lima",
});

function hora(valor: string) {
  return fecha.format(new Date(valor));
}

function enlace(base: Parametros, cambios: Parametros) {
  const todo = { ...base, ...cambios };
  const query = new URLSearchParams();
  for (const [clave, valor] of Object.entries(todo)) if (valor) query.set(clave, valor);
  const texto = query.toString();
  return texto ? `/docente?${texto}` : "/docente";
}

export default async function Docente({ searchParams }: { searchParams: Promise<Parametros> }) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");

  const parametros = await searchParams;
  const vista = parametros.vista === "conversaciones" || parametros.sesion ? "conversaciones" : "panel";
  const conDemo = parametros.demo === "1";
  const persistentes: Parametros = { demo: conDemo ? "1" : undefined };

  return (
    <div className="flex h-dvh flex-col bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#d4e1f7] bg-white px-6 py-3">
        <div className="flex items-baseline gap-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
            Pluma
          </p>
          <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
            Sala del docente
          </h1>
        </div>
        <nav className="flex rounded-full bg-[#eef3fc] p-1 text-sm font-semibold" aria-label="Vistas">
          {([
            ["panel", "Panel"],
            ["conversaciones", "Conversaciones"],
          ] as const).map(([clave, nombre]) => (
            <Link
              key={clave}
              href={enlace(persistentes, { vista: clave === "panel" ? undefined : clave })}
              aria-current={vista === clave ? "page" : undefined}
              className={`rounded-full px-4 py-1.5 transition ${vista === clave ? "bg-[#0061ff] text-white" : "text-[#00286b] hover:bg-white"}`}
            >
              {nombre}
            </Link>
          ))}
        </nav>
        <Link
          href={enlace({ ...parametros }, { demo: conDemo ? undefined : "1" })}
          className="text-xs text-[#44608f] hover:text-[#0061ff]"
          title="Las cuentas demo son las de prueba del equipo"
        >
          {conDemo ? "☑" : "☐"} Incluir cuentas demo en las métricas
        </Link>
        {/* Misma salida que el chat del alumno: cierra la sesión y vuelve al login. */}
        <form action="/auth/salir" method="post">
          <button
            type="submit"
            className="rounded-full border border-[#d4e1f7] px-4 py-1.5 text-sm font-semibold text-[#00286b] transition hover:border-[#0061ff] hover:text-[#0061ff]"
          >
            Salir
          </button>
        </form>
      </header>

      {vista === "panel" ? (
        <VistaPanel conDemo={conDemo} />
      ) : (
        <VistaConversaciones parametros={parametros} persistentes={persistentes} />
      )}
    </div>
  );
}

async function leerDatos() {
  const supabase = await createClient();
  const [turnos, pruebas, practicas] = await Promise.all([
    supabase.rpc("turnos_docente", { p_dias: DIAS }),
    supabase.rpc("pruebas_docente"),
    supabase.rpc("practicas_docente", { p_dias: DIAS }),
  ]);
  if (turnos.error) console.error("docente turnos", turnos.error.code);
  if (pruebas.error) console.error("docente pruebas", pruebas.error.code);
  // Sin la migración de la práctica, el resto del panel sigue funcionando.
  if (practicas.error) console.error("docente practicas", practicas.error.code);
  return {
    error: Boolean(turnos.error || pruebas.error),
    turnos: (turnos.data ?? []) as FilaTurno[],
    pruebas: (pruebas.data ?? []) as FilaPrueba[],
    practicas: practicas.error ? null : ((practicas.data ?? []) as FilaEvento[]),
  };
}

async function VistaPanel({ conDemo }: { conDemo: boolean }) {
  const supabase = await createClient();
  const [{ error, turnos, pruebas, practicas }, quizzes, fotos, erroresFoto] = await Promise.all([
    leerDatos(),
    supabase.rpc("quiz_practico_docente", { p_dias: DIAS }),
    supabase.rpc("fotos_docente"),
    supabase.rpc("foto_errores_docente", { p_dias: 7 }),
  ]);
  if (error) {
    return (
      <main className="flex flex-1 items-center justify-center p-8">
        <p className="max-w-md text-center text-sm leading-6 text-[#44608f]">
          No se pudieron leer las métricas. Si es la primera vez, falta aplicar la migración
          <code className="mx-1 rounded bg-white px-1">20261203100000_panel_docente.sql</code>
          en Supabase.
        </p>
      </main>
    );
  }
  const datos = armarPanel(turnos, pruebas, { incluirDemo: conDemo });
  return (
    <main className="scroll-thin flex-1 overflow-y-auto">
      <p className="mx-auto max-w-6xl px-8 pt-6 text-sm text-[#44608f]">
        Últimos {DIAS} días{conDemo ? ", con las cuentas demo" : ", sin las cuentas demo"}. Los datos se actualizan al recargar la página.
      </p>
      <Panel datos={datos} />
      {practicas && (
        <div className="mx-auto max-w-6xl px-8 pb-8">
          <PanelPractica datos={armarPractica(practicas, { incluirDemo: conDemo })} />
        </div>
      )}
      <div className="mx-auto grid max-w-6xl gap-5 px-8 pb-8">
        {quizzes.data && <PanelQuizzes filas={quizzes.data} />}
        {fotos.data && erroresFoto.data && <PanelFotos filas={fotos.data} errores={erroresFoto.data} />}
      </div>
    </main>
  );
}

async function VistaConversaciones({ parametros, persistentes }: { parametros: Parametros; persistentes: Parametros }) {
  const supabase = await createClient();
  const { data: listaRaw } = await supabase.rpc("conversaciones_docente");
  let lista = (listaRaw ?? []) as Conversacion[];

  const tema = temaPorId(parametros.tema);
  if (tema) {
    const { turnos } = await leerDatos();
    const conTema = new Set(consultas(turnos).filter((c) => c.tema.id === tema.id).map((c) => c.sesionId));
    lista = lista.filter((fila) => conTema.has(fila.sesion_id));
  }

  const elegida = lista.find((fila) => fila.sesion_id === parametros.sesion) ?? lista[0] ?? null;
  const { data: hiloRaw } = elegida
    ? await supabase.rpc("hilo_docente", { p_sesion: elegida.sesion_id })
    : { data: [] };
  const hilo = (hiloRaw ?? []) as Turno[];
  const base: Parametros = { ...persistentes, vista: "conversaciones", tema: tema?.id };

  return (
    <div className="flex min-h-0 flex-1">
      <aside className="flex w-[22rem] shrink-0 flex-col border-r border-[#d4e1f7] bg-white">
        <div className="border-b border-[#d4e1f7] px-5 py-4">
          <p className="text-sm leading-5 text-[#44608f]">
            {lista.length} {lista.length === 1 ? "conversación" : "conversaciones"}
            {tema ? ` sobre ${tema.nombre}` : ""}. Aquí se lee lo que el alumno escribió y lo que respondió Pluma.
          </p>
          {tema && (
            <Link href={enlace(persistentes, { vista: "conversaciones" })} className="mt-2 inline-block text-xs font-semibold text-[#0061ff] hover:underline">
              Quitar el filtro de tema
            </Link>
          )}
        </div>
        <nav className="scroll-thin flex-1 space-y-1 overflow-y-auto p-3">
          {lista.map((fila) => {
            const activa = fila.sesion_id === elegida?.sesion_id;
            return (
              <Link
                key={fila.sesion_id}
                href={enlace(base, { sesion: fila.sesion_id })}
                className={`block rounded-2xl px-3 py-3 transition ${activa ? "bg-[#0061ff] text-white" : "hover:bg-[#e7f0ff]"}`}
              >
                <span className="flex items-baseline justify-between gap-3">
                  <span className="truncate text-sm font-semibold">{fila.alumno}</span>
                  <span className={`shrink-0 text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>{fila.turnos}</span>
                </span>
                <span className={`mt-1 block text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>{hora(fila.inicio)}</span>
                <span className={`mt-2 line-clamp-2 block text-sm leading-5 ${activa ? "text-white/90" : "text-[#00286b]"}`}>
                  {fila.preview || "Sin texto"}
                </span>
              </Link>
            );
          })}
          {lista.length === 0 && <p className="px-2 py-8 text-sm leading-6 text-[#44608f]">Todavía no hay conversaciones guardadas.</p>}
        </nav>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-[#d4e1f7] bg-white px-8 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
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
                <div className={`max-w-[40rem] rounded-3xl px-5 py-4 ${deAlumno ? "border border-[#d4e1f7] bg-white shadow-sm" : "bg-[#0e1f45] text-white"}`}>
                  <p
                    className={`text-[11px] font-semibold uppercase tracking-[0.14em] ${deAlumno ? "text-[#0061ff]" : "text-[#67e7ff]"}`}
                    style={{ fontFamily: "var(--font-display)" }}
                  >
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
          {elegida && hilo.length === 0 && <p className="text-sm text-[#44608f]">Esta conversación no tiene turnos visibles.</p>}
        </div>
        <footer className="border-t border-[#d4e1f7] px-8 py-3 text-xs text-[#44608f]">Vista del docente. No se puede escribir desde aquí.</footer>
      </main>
    </div>
  );
}
