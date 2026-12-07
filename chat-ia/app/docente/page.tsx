import Link from "next/link";
import { redirect } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { PanelFotos, PanelQuizzes } from "@/components/docente/PanelFormatos";
import { leerHiloDocente, leerPanelDocente, leerTurnosDocente, seleccionarSeccion } from "@/lib/docente-secciones";
import { armarPractica, type FilaEvento } from "@/lib/practica-panel";
import { armarPanel, consultas, ejemplosPorTema, filtrarConsultas, tiposDeError, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import { createClient } from "@/lib/supabase/server";
import { temaPorId } from "@/lib/temas";

type Turno = {
  rol: string;
  texto: string | null;
  creado: string;
};

type Parametros = { sesion?: string; vista?: string; tema?: string; demo?: string; senal?: string; error?: string; seccion?: string };
type Busqueda = Omit<Parametros, "seccion"> & { seccion?: string | string[] };

const SENALES = [
  { id: "solucion", nombre: "Pidió la solución sin intentar" },
  { id: "pulgar", nombre: "Pulgar abajo" },
  { id: "respaldo", nombre: "Sin respaldo en el manual" },
] as const;

const DIAS = 120;

function enlace(base: Parametros, cambios: Parametros) {
  const todo = { ...base, ...cambios };
  const query = new URLSearchParams();
  for (const [clave, valor] of Object.entries(todo)) if (valor) query.set(clave, valor);
  const texto = query.toString();
  return texto ? `/docente?${texto}` : "/docente";
}

export default async function Docente({ searchParams }: { searchParams: Promise<Busqueda> }) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) redirect("/login");
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("rol")
    .eq("user_id", user.id)
    .maybeSingle();
  if (perfil?.rol !== "docente") redirect("/");

  const { seccion: solicitada, ...busqueda } = await searchParams;
  const { data: secciones, error: errorSecciones } = await supabase
    .from("secciones").select("id, nombre").order("nombre");
  const seccion = seleccionarSeccion(solicitada, secciones ?? []);
  const parametros: Parametros = { ...busqueda, seccion: seccion ?? undefined };
  const vista = parametros.vista === "conversaciones" || parametros.sesion ? "conversaciones" : "panel";
  const conDemo = parametros.demo === "1";
  const persistentes: Parametros = { demo: conDemo ? "1" : undefined, seccion: parametros.seccion };
  const filtros = { vista: vista === "conversaciones" ? vista : undefined, demo: persistentes.demo,
    tema: parametros.tema, senal: parametros.senal, error: parametros.error };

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
        <form action="/docente" className="flex items-center gap-2 text-sm">
          {Object.entries(filtros).map(([clave, valor]) => valor && <input key={clave} type="hidden" name={clave} value={valor} />)}
          <label htmlFor="seccion">Sección</label>
          <select key={seccion === null ? "invalida" : seccion ?? "todas"} id="seccion" name="seccion" defaultValue={seccion === null ? "invalida" : seccion ?? ""}
            className="rounded-lg border border-[#d4e1f7] bg-white px-2 py-1.5">
            {seccion === null && <option value="invalida" disabled>Sección no disponible</option>}
            <option value="">Todas mis secciones</option>
            {secciones?.map(({ id, nombre }) => <option key={id} value={id}>{nombre}</option>)}
          </select>
          <button className="rounded-lg bg-[#eef3fc] px-3 py-1.5 font-semibold hover:bg-[#d4e1f7]" type="submit">Filtrar</button>
        </form>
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

      {errorSecciones || seccion === null ? (
        <main className="p-8 text-sm text-[#44608f]">
          {errorSecciones ? "No se pudieron cargar tus secciones. Intenta recargar la página." : "La sección solicitada no está disponible."}
        </main>
      ) : vista === "panel" ? (
        <VistaPanel conDemo={conDemo} seccion={seccion} />
      ) : (
        <VistaConversaciones parametros={parametros} persistentes={persistentes} />
      )}
    </div>
  );
}

async function VistaPanel({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  const supabase = await createClient();
  const [turnos, pruebas, practicas, quizzes, fotos, erroresFoto] = await leerPanelDocente(supabase, DIAS, seccion);
  if (turnos.error) console.error("docente turnos", turnos.error.code);
  if (pruebas.error) console.error("docente pruebas", pruebas.error.code);
  // Sin la migración de la práctica, el resto del panel sigue funcionando.
  if (practicas.error) console.error("docente practicas", practicas.error.code);
  if (turnos.error || pruebas.error) {
    return (
      <main className="flex flex-1 items-center justify-center p-8">
        <p className="max-w-md text-center text-sm leading-6 text-[#44608f]">
          No se pudieron leer las métricas. Intenta recargar la página.
        </p>
      </main>
    );
  }
  const datos = armarPanel((turnos.data ?? []) as FilaTurno[], (pruebas.data ?? []) as FilaPrueba[], { incluirDemo: conDemo });
  return (
    <main className="scroll-thin flex-1 overflow-y-auto">
      <p className="mx-auto max-w-6xl px-8 pt-6 text-sm text-[#44608f]">
        Últimos {DIAS} días{conDemo ? ", con las cuentas demo" : ", sin las cuentas demo"}. Los datos se actualizan al recargar la página.
      </p>
      <Panel datos={datos} />
      {practicas.data && (
        <div className="mx-auto max-w-6xl px-8 pb-8">
          <PanelPractica datos={armarPractica(practicas.data as FilaEvento[], { incluirDemo: conDemo })} />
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
  const resultado = await leerTurnosDocente(supabase, DIAS, persistentes.seccion);
  if (resultado.error) console.error("docente turnos", resultado.error.code);
  const turnos = (resultado.data ?? []) as FilaTurno[];
  const conDemo = persistentes.demo === "1";
  const lista = consultas(conDemo ? turnos : turnos.filter((fila) => !fila.de_demo));
  const tema = temaPorId(parametros.tema);
  const senal = SENALES.find((item) => item.id === parametros.senal)?.id;
  const tipoError = parametros.error;
  const filtradas = filtrarConsultas(lista, { temaId: tema?.id, tipoError, senal });
  const ejemplos = ejemplosPorTema(filtradas, 3);
  const tipos = tiposDeError(lista);
  const temas = [...new Map(lista.map((consulta) => [consulta.tema.id, consulta.tema])).values()].sort((a, b) =>
    a.nombre.localeCompare(b.nombre, "es"),
  );
  const elegidaId = parametros.sesion ?? ejemplos[0]?.ejemplos[0]?.sesionId ?? null;
  const elegida = ejemplos.flatMap((grupo) => grupo.ejemplos).find((item) => item.sesionId === elegidaId)
    ?? (elegidaId ? { sesionId: elegidaId, alumno: "Conversación", texto: "" } : null);
  const { data: hiloRaw } = elegida
    ? await leerHiloDocente(supabase, elegida.sesionId, persistentes.seccion)
    : { data: [] };
  const hilo = (hiloRaw ?? []) as Turno[];
  const base: Parametros = { ...persistentes, vista: "conversaciones", tema: tema?.id, senal, error: tipoError };
  const hayFiltro = Boolean(tema || senal || tipoError);

  return (
    <div className="flex min-h-0 flex-1">
      <aside className="flex w-[24rem] shrink-0 flex-col border-r border-[#d4e1f7] bg-white">
        <div className="border-b border-[#d4e1f7] px-5 py-4">
          <p className="text-sm leading-5 text-[#44608f]">
            Por tema, hasta 3 preguntas típicas ya agrupadas. No es la lista completa de hilos.
          </p>
          {temas.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {temas.map((item) => {
                const activo = tema?.id === item.id;
                return (
                  <Link
                    key={item.id}
                    href={enlace(base, { tema: activo ? undefined : item.id, sesion: undefined })}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${activo ? "bg-[#0061ff] text-white" : "bg-[#eef3fc] text-[#00286b] hover:bg-[#e7f0ff]"}`}
                  >
                    {item.nombre}
                  </Link>
                );
              })}
            </div>
          )}
          <div className="mt-3 flex flex-wrap gap-1.5">
            {SENALES.map((item) => {
              const activo = senal === item.id;
              return (
                <Link
                  key={item.id}
                  href={enlace(base, { senal: activo ? undefined : item.id, sesion: undefined })}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${activo ? "bg-[#0061ff] text-white" : "bg-[#eef3fc] text-[#00286b] hover:bg-[#e7f0ff]"}`}
                >
                  {item.nombre}
                </Link>
              );
            })}
          </div>
          {tipos.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {tipos.map((tipo) => {
                const activo = tipoError === tipo;
                return (
                  <Link
                    key={tipo}
                    href={enlace(base, { error: activo ? undefined : tipo, sesion: undefined })}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${activo ? "bg-[#0e1f45] text-white" : "bg-[#eef3fc] text-[#00286b] hover:bg-[#e7f0ff]"}`}
                  >
                    {tipo}
                  </Link>
                );
              })}
            </div>
          )}
          {hayFiltro && (
            <Link href={enlace(persistentes, { vista: "conversaciones" })} className="mt-2 inline-block text-xs font-semibold text-[#0061ff] hover:underline">
              Quitar filtros
            </Link>
          )}
        </div>
        <nav className="scroll-thin flex-1 space-y-3 overflow-y-auto p-3">
          {ejemplos.map((grupo) => (
            <div key={grupo.tema.id}>
              <p className="px-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#44608f]">{grupo.tema.nombre}</p>
              <div className="mt-1 space-y-1">
                {grupo.ejemplos.map((ejemplo) => {
                  const activa = ejemplo.sesionId === elegida?.sesionId;
                  return (
                    <Link
                      key={`${grupo.tema.id}-${ejemplo.sesionId}-${ejemplo.texto}`}
                      href={enlace(base, { sesion: ejemplo.sesionId })}
                      className={`block rounded-2xl px-3 py-3 transition ${activa ? "bg-[#0061ff] text-white" : "hover:bg-[#e7f0ff]"}`}
                    >
                      <span className="flex items-baseline justify-between gap-3">
                        <span className="truncate text-sm font-semibold">{ejemplo.alumno}</span>
                        <span className={`shrink-0 text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>
                          {ejemplo.alumnos} {ejemplo.alumnos === 1 ? "alumno" : "alumnos"}
                        </span>
                      </span>
                      <span className={`mt-2 line-clamp-3 block text-sm leading-5 ${activa ? "text-white/90" : "text-[#00286b]"}`}>
                        {ejemplo.texto}
                      </span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
          {ejemplos.length === 0 && <p className="px-2 py-8 text-sm leading-6 text-[#44608f]">Ningún caso coincide con estos filtros.</p>}
        </nav>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-[#d4e1f7] bg-white px-8 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
              Conversación
            </p>
            <h2 className="text-lg font-semibold">{elegida ? elegida.alumno : "Elige un caso"}</h2>
          </div>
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
