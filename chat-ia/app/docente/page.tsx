import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Panel } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { PanelFotos, PanelQuizzes } from "@/components/docente/PanelFormatos";
import { seleccionarSeccion } from "@/lib/docente-secciones";
import { leerActivosQuiz, leerFotos, leerHilo, leerPracticas, leerPruebasDocente, leerQuiz, leerTurnos } from "@/lib/leer-sala";
import { alumnosRecientes, anuncioLectura, DIAS_ACTIVOS, DIAS_FOTO, DIAS_PANEL, mensajeModulo, notaDemo } from "@/lib/metricas-panel";
import { armarPanel, consultas, ejemplosPorTema, filtrarConsultas, tiposDeError } from "@/lib/panel";
import { armarPractica } from "@/lib/practica-panel";
import { createClient } from "@/lib/supabase/server";
import { LogoUp } from "@/components/LogoUp";
import { temaPorId } from "@/lib/temas";

type Parametros = { sesion?: string; vista?: string; tema?: string; demo?: string; senal?: string; error?: string; seccion?: string };
type Busqueda = Omit<Parametros, "seccion"> & { seccion?: string | string[] };

const SENALES = [
  { id: "solucion", nombre: "Pidió la solución sin intentar" },
  { id: "pulgar", nombre: "Pulgar abajo" },
  { id: "respaldo", nombre: "Sin respaldo en el manual" },
] as const;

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
        <div className="flex items-center gap-3">
          <LogoUp className="h-11 w-11" />
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
              Agente AI Tutor
            </p>
            <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
              Sala del docente
            </h1>
          </div>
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
          title="Las cuentas demo son las de prueba del equipo. Cada tarjeta dice si pudo aplicar este interruptor."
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

function Cargando({ nombre }: { nombre: string }) {
  return (
    <section className="mx-auto max-w-6xl px-8 py-4" aria-busy="true">
      <p className="rounded-3xl border border-[#d4e1f7] bg-white px-6 py-8 text-sm text-[#44608f]">Cargando {nombre}…</p>
    </section>
  );
}

function TarjetaError({ titulo, nombre }: { titulo: string; nombre: string }) {
  return (
    <section className="scroll-mt-6 rounded-3xl border border-[#fdba74] bg-[#fff7ed] p-6" role="alert">
      <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#9a3412]">{titulo}</h2>
      <p className="mt-2 text-sm leading-6 text-[#9a3412]">{mensajeModulo(nombre, true, 0, "").texto}</p>
    </section>
  );
}

async function BloqueResumen({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  const ahora = new Date();
  const [turnos, pruebas, practicas, activos] = await Promise.all([
    leerTurnos(seccion),
    leerPruebasDocente(seccion),
    leerPracticas(seccion),
    leerActivosQuiz(conDemo, seccion),
  ]);
  if (turnos.error || pruebas.error) {
    const cual = turnos.error && pruebas.error
      ? "las preguntas y las prácticas"
      : turnos.error ? "las preguntas" : "las prácticas de opción múltiple";
    return (
      <div className="mx-auto max-w-6xl px-8 py-4">
        <TarjetaError titulo="Resumen" nombre={cual} />
      </div>
    );
  }
  const extra = new Set<string>(activos.ok ? activos.alumnos : []);
  if (!practicas.error) {
    for (const nombre of alumnosRecientes(practicas.filas, conDemo, ahora.getTime())) extra.add(nombre);
  }
  const datos = armarPanel(turnos.filas, pruebas.filas, {
    incluirDemo: conDemo,
    ahora,
    ventanaDias: DIAS_PANEL,
    activosExtra: [...extra],
    incluyeQuiz: activos.ok,
    avisoActivos: practicas.error ? "La práctica paso a paso no entró: falló su lectura" : undefined,
  });
  return (
    <>
      <div className="mx-auto max-w-6xl space-y-1 px-8 pt-4 text-xs leading-5 text-[#44608f]">
        <p>{anuncioLectura("Turnos", turnos.filas.length, turnos.completo, DIAS_PANEL, turnos.falloParcial)}</p>
        <p>{anuncioLectura("Prácticas de opción múltiple", pruebas.filas.length, pruebas.completo, DIAS_PANEL, pruebas.falloParcial)}</p>
      </div>
      <Panel datos={datos} />
    </>
  );
}

async function BloquePractica({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  const practicas = await leerPracticas(seccion);
  return (
    <div className="mx-auto max-w-6xl px-8 pb-4">
      {practicas.error ? <TarjetaError titulo="Práctica paso a paso" nombre="la práctica paso a paso" /> : (
        <>
          <p className="mb-3 text-xs text-[#44608f]">{anuncioLectura("Práctica paso a paso", practicas.filas.length, practicas.completo, DIAS_PANEL, practicas.falloParcial)}</p>
          <PanelPractica
            datos={armarPractica(practicas.filas, { incluirDemo: conDemo })}
            nota={notaDemo(conDemo, true, DIAS_PANEL, "Esta tarjeta")}
          />
        </>
      )}
    </div>
  );
}

async function BloqueQuiz({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  const quiz = await leerQuiz(conDemo, seccion);
  return (
    <div className="mx-auto max-w-6xl px-8 pb-4">
      <PanelQuizzes
        error={quiz.error}
        filas={quiz.filas}
        detalle={quiz.detalle}
        nota={notaDemo(conDemo, quiz.demoAplicado, DIAS_PANEL, "Quizzes")}
      />
    </div>
  );
}

async function BloqueFotos({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  const fotos = await leerFotos(conDemo, seccion);
  return (
    <div className="mx-auto max-w-6xl px-8 pb-8">
      <PanelFotos
        error={fotos.error}
        errorDetalle={fotos.errorDetalle}
        filas={fotos.filas}
        errores={fotos.errores}
        nota={notaDemo(conDemo, fotos.demoAplicado, DIAS_FOTO, "Fotos")}
      />
    </div>
  );
}

async function VistaPanel({ conDemo, seccion }: { conDemo: boolean; seccion?: string }) {
  return (
    <main className="scroll-thin flex-1 overflow-y-auto">
      <p className="mx-auto max-w-6xl px-8 pt-6 text-sm leading-6 text-[#44608f]">
        Preguntas, prácticas con fecha y quizzes: últimos {DIAS_PANEL} días.
        Las prácticas sin fecha van en una serie aparte.
        Activos: últimos {DIAS_ACTIVOS} días.
        Fotos: últimos {DIAS_FOTO} días.
        {conDemo ? " Con cuentas demo, cuando la tarjeta puede aplicarlas." : " Sin cuentas demo."}
        {" "}Una prueba sin respuestas no cuenta como alumno. Los datos se actualizan al recargar.
      </p>
      <Suspense fallback={<Cargando nombre="el resumen" />}>
        <BloqueResumen conDemo={conDemo} seccion={seccion} />
      </Suspense>
      <Suspense fallback={<Cargando nombre="la práctica paso a paso" />}>
        <BloquePractica conDemo={conDemo} seccion={seccion} />
      </Suspense>
      <Suspense fallback={<Cargando nombre="los quizzes" />}>
        <BloqueQuiz conDemo={conDemo} seccion={seccion} />
      </Suspense>
      <Suspense fallback={<Cargando nombre="las fotos" />}>
        <BloqueFotos conDemo={conDemo} seccion={seccion} />
      </Suspense>
    </main>
  );
}

async function VistaConversaciones({ parametros, persistentes }: { parametros: Parametros; persistentes: Parametros }) {
  const lectura = await leerTurnos(persistentes.seccion);
  const conDemo = persistentes.demo === "1";
  const turnos = conDemo ? lectura.filas : lectura.filas.filter((fila) => !fila.de_demo);
  const lista = consultas(turnos);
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
  const hilo = elegida ? await leerHilo(elegida.sesionId, persistentes.seccion) : { error: false, turnos: [] };
  const base: Parametros = { ...persistentes, vista: "conversaciones", tema: tema?.id, senal, error: tipoError };
  const hayFiltro = Boolean(tema || senal || tipoError);

  return (
    <div className="flex min-h-0 flex-1">
      <aside className="flex w-[24rem] shrink-0 flex-col border-r border-[#d4e1f7] bg-white">
        <div className="border-b border-[#d4e1f7] px-5 py-4">
          <p className="text-sm leading-5 text-[#44608f]">
            Por tema, hasta 3 preguntas típicas ya agrupadas. No es la lista completa de hilos.
          </p>
          {!lectura.error && (
            <p className="mt-2 text-xs leading-5 text-[#44608f]">{anuncioLectura("Turnos", lectura.filas.length, lectura.completo, DIAS_PANEL, lectura.falloParcial)}</p>
          )}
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
                      {ejemplo.temas.length > 1 && (
                        <span className={`mt-1 block text-[11px] ${activa ? "text-white/70" : "text-[#44608f]"}`}>
                          Abarca {ejemplo.temas.map((item) => item.nombre).join(", ")}
                        </span>
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
          {lectura.error ? (
            <p role="alert" className="px-2 py-8 text-sm leading-6 text-[#9a3412]">{mensajeModulo("las conversaciones", true, 0, "").texto}</p>
          ) : ejemplos.length === 0 ? (
            <p className="px-2 py-8 text-sm leading-6 text-[#44608f]">Ningún caso coincide con estos filtros.</p>
          ) : null}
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
          {hilo.error ? (
            <p role="alert" className="text-sm leading-6 text-[#9a3412]">No se pudo leer esta conversación. No significa que no tenga turnos.</p>
          ) : hilo.turnos.map((turno, indice) => {
            const deAlumno = turno.rol === "user";
            return (
              <article key={`${turno.creado}-${indice}`} className={`flex ${deAlumno ? "justify-start" : "justify-end"}`}>
                <div className={`max-w-[40rem] rounded-3xl px-5 py-4 ${deAlumno ? "border border-[#d4e1f7] bg-white shadow-sm" : "bg-[#0e1f45] text-white"}`}>
                  <p
                    className={`text-[11px] font-semibold uppercase tracking-[0.14em] ${deAlumno ? "text-[#0061ff]" : "text-[#67e7ff]"}`}
                    style={{ fontFamily: "var(--font-display)" }}
                  >
                    {deAlumno ? "Estudiante" : "Agente AI Tutor"}
                  </p>
                  {/* Mismo formato que ve el alumno: negritas, listas y tablas, no el markdown crudo. */}
                  <div className="prose-chat mt-2 text-[15px] leading-7">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{turno.texto || "…"}</ReactMarkdown>
                  </div>
                </div>
              </article>
            );
          })}
          {!hilo.error && elegida && hilo.turnos.length === 0 && <p className="text-sm text-[#44608f]">Esta conversación no tiene turnos visibles.</p>}
        </div>
        <footer className="border-t border-[#d4e1f7] px-8 py-3 text-xs text-[#44608f]">Vista del docente. No se puede escribir desde aquí.</footer>
      </main>
    </div>
  );
}
