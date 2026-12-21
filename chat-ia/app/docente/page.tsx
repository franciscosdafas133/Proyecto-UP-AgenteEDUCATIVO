import Link from "next/link";
import { redirect } from "next/navigation";
import { cache, Suspense } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AvisoSemanal, type PuntoAviso } from "@/components/docente/AvisoSemanal";
import { InterruptorPrueba } from "@/components/docente/InterruptorPrueba";
import { CalidadYTendencia, ComoPidenAyuda, TablaAlumnos, TemasYErrores } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { PanelFotos, PanelQuizzes } from "@/components/docente/PanelFormatos";
import { Identidad } from "@/components/docente/Identidad";
import { Resumen } from "@/components/docente/Resumen";
import { SelectorSeccion } from "@/components/docente/SelectorSeccion";
import FormSalir from "@/components/FormSalir";
import { cargarAlias, correoDeCodigo, directorioDe, esCodigoAlumno, mostrar } from "@/lib/alias";
import { datosPruebaActivos } from "@/lib/datos-prueba-estado";
import { armarFicha, pasoDeAlumno } from "@/lib/ficha-alumno";
import { seleccionarSeccion } from "@/lib/docente-secciones";
import { leerActivosQuiz, leerFotos, leerHilo, leerPracticas, leerPruebasDocente, leerQuiz, leerTurnos } from "@/lib/leer-sala";
import { alumnosRecientes, anuncioLectura, DIAS_FOTO, DIAS_PANEL, mensajeModulo, notaDemo } from "@/lib/metricas-panel";
import { armarPanel, consultas, ejemplosPorTema, filtrarConsultas, tiposDeError } from "@/lib/panel";
import { armarPractica } from "@/lib/practica-panel";
import { resumirIntentos } from "@/lib/intentos-panel";
import { claveSemana, focoDeClase, PERIODOS, periodoDe, saludo } from "@/lib/resumen-docente";
import { createClient } from "@/lib/supabase/server";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import { temaPorId } from "@/lib/temas";

// Por ahora se trabaja con las cuentas demo: el panel siempre las incluye (antes había una casilla).
const INCLUIR_DEMO = true;

type Parametros = { sesion?: string; vista?: string; tema?: string; senal?: string; error?: string; seccion?: string; alumno?: string; periodo?: string };
type Busqueda = Omit<Parametros, "seccion"> & { seccion?: string | string[] };
type Vista = "resumen" | "temas" | "alumnos" | "actividad" | "conversaciones" | "alumno";

const PESTANAS = [
  ["resumen", "Resumen"],
  ["temas", "Temas y errores"],
  ["alumnos", "Alumnos"],
  ["actividad", "Actividad"],
  ["conversaciones", "Conversaciones"],
] as const;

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

function vistaDe(parametros: Parametros, codigoAlumno: string | undefined): Vista {
  if (codigoAlumno) return "alumno";
  if (parametros.vista === "conversaciones" || parametros.sesion) return "conversaciones";
  if (parametros.vista === "temas" || parametros.vista === "alumnos" || parametros.vista === "actividad") return parametros.vista;
  return "resumen";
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
  const codigoAlumno = esCodigoAlumno(parametros.alumno) ? parametros.alumno : undefined;
  const vista = vistaDe(parametros, codigoAlumno);
  const periodo = periodoDe(parametros.periodo);
  // El periodo por omisión (7 días) no va en la dirección.
  const persistentes: Parametros = { seccion: parametros.seccion, periodo: periodo.id === PERIODOS[0].id ? undefined : periodo.id };
  const ocultos = {
    vista: vista === "resumen" || vista === "alumno" ? undefined : vista,
    periodo: persistentes.periodo,
    tema: parametros.tema, senal: parametros.senal, error: parametros.error,
  };
  const pestana = vista === "alumno" ? "alumnos" : vista;

  return (
    <div className="flex h-dvh flex-col bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#d4e1f7] bg-white px-6 py-3">
        <div className="flex items-center gap-3">
          <AvatarEduka className="h-12 w-12" />
          <div>
            <NombreEduka tono="navy" className="h-4" />
            <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
              Sala del docente
            </h1>
          </div>
        </div>
        <nav className="flex flex-wrap rounded-full bg-[#eef3fc] p-1 text-sm font-semibold" aria-label="Vistas">
          {PESTANAS.map(([clave, nombre]) => (
            <Link
              key={clave}
              href={enlace(persistentes, { vista: clave === "resumen" ? undefined : clave })}
              aria-current={pestana === clave ? "page" : undefined}
              className={`rounded-full px-4 py-1.5 transition ${pestana === clave ? "bg-[#0061ff] text-white" : "text-[#00286b] hover:bg-white"}`}
            >
              {nombre}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          <SelectorSeccion secciones={secciones ?? []} seleccion={seccion ?? ""} invalida={seccion === null} ocultos={ocultos} />
          {/* Misma salida que el chat del alumno: cierra la sesión y vuelve al login. */}
          <FormSalir>
            <button
              type="submit"
              className="rounded-full border border-[#d4e1f7] px-4 py-1.5 text-sm font-semibold text-[#00286b] transition hover:border-[#0061ff] hover:text-[#0061ff]"
            >
              Salir
            </button>
          </FormSalir>
        </div>
      </header>

      {errorSecciones || seccion === null ? (
        <main className="p-8 text-sm text-[#44608f]">
          {errorSecciones ? "No se pudieron cargar tus secciones. Intenta recargar la página." : "La sección solicitada no está disponible."}
        </main>
      ) : vista === "alumno" && codigoAlumno ? (
        <VistaAlumno codigo={codigoAlumno} persistentes={persistentes} />
      ) : vista === "conversaciones" ? (
        <VistaConversaciones parametros={parametros} persistentes={persistentes} dias={periodo.dias} />
      ) : (
        <main className="scroll-thin flex-1 overflow-y-auto">
          <div className="mx-auto max-w-6xl space-y-5 px-8 py-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="mr-1 text-[#44608f]">Periodo</span>
                {PERIODOS.map((item) => (
                  <Link
                    key={item.id}
                    href={enlace({ ...persistentes, vista: vista === "resumen" ? undefined : vista }, { periodo: item.id === PERIODOS[0].id ? undefined : item.id })}
                    aria-current={periodo.id === item.id ? "true" : undefined}
                    className={`rounded-full px-4 py-1.5 font-semibold transition ${periodo.id === item.id ? "bg-[#0e1f45] text-white" : "border border-[#d4e1f7] bg-white hover:border-[#0061ff]"}`}
                  >
                    {item.nombre}
                  </Link>
                ))}
              </div>
              <InterruptorPrueba activo={await datosPruebaActivos(user.id)} />
            </div>
            <Suspense key={`${vista}-${seccion ?? ""}-${periodo.id}`} fallback={<Cargando />}>
              {vista === "resumen" ? <VistaResumen seccion={seccion} persistentes={persistentes} dias={periodo.dias} />
                : vista === "temas" ? <VistaTemas seccion={seccion} dias={periodo.dias} />
                  : vista === "alumnos" ? <VistaAlumnos seccion={seccion} persistentes={persistentes} dias={periodo.dias} />
                    : <VistaActividad seccion={seccion} persistentes={persistentes} dias={periodo.dias} />}
            </Suspense>
          </div>
        </main>
      )}
    </div>
  );
}

function Cargando() {
  return (
    <p className="rounded-3xl border border-[#d4e1f7] bg-white px-6 py-8 text-sm text-[#44608f]" aria-busy="true">Cargando…</p>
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

function enlaceFicha(persistentes: Parametros) {
  return (codigo: string) => enlace(persistentes, { alumno: codigo });
}

// Lo que comparten Resumen, Temas y errores, Alumnos y Actividad. Una sola lectura por petición.
const cargarSala = cache(async (seccion: string | undefined, dias: number) => {
  const ahora = new Date();
  const [turnos, pruebas, practicas, activos] = await Promise.all([
    leerTurnos(seccion, dias),
    leerPruebasDocente(seccion, dias),
    leerPracticas(seccion, dias),
    leerActivosQuiz(INCLUIR_DEMO, seccion),
  ]);
  if (turnos.error || pruebas.error) {
    const cual = turnos.error && pruebas.error
      ? "las preguntas y las prácticas"
      : turnos.error ? "las preguntas" : "las prácticas de opción múltiple";
    return { error: cual } as const;
  }
  const extra = new Set<string>(activos.ok ? activos.alumnos : []);
  if (!practicas.error) {
    for (const nombre of alumnosRecientes(practicas.filas, INCLUIR_DEMO, ahora.getTime())) extra.add(nombre);
  }
  const datos = armarPanel(turnos.filas, pruebas.filas, {
    incluirDemo: INCLUIR_DEMO,
    ahora,
    ventanaDias: dias,
    activosExtra: [...extra],
    incluyeQuiz: activos.ok,
    avisoActivos: practicas.error ? "La práctica paso a paso no entró: falló su lectura" : undefined,
  });
  const practica = practicas.error ? null : armarPractica(practicas.filas, { incluirDemo: INCLUIR_DEMO });
  const alias = await cargarAlias(
    [
      ...datos.alumnos.map((fila) => fila.alumno),
      ...datos.ayuda.alumnosSolucion.map((fila) => fila.alumno),
      ...(practica?.alumnosAyuda.map((fila) => fila.alumno) ?? []),
    ],
    seccion,
  );
  // Solo se avisa cuando una lectura quedó incompleta: la lectura completa no necesita explicación.
  const avisos = [
    ["Preguntas", turnos],
    ["Prácticas de opción múltiple", pruebas],
    ["Práctica paso a paso", practicas],
  ] as const;
  return {
    datos,
    practica,
    directorio: directorioDe(alias),
    avisos: avisos
      .filter(([, lectura]) => !lectura.error && (!lectura.completo || lectura.falloParcial))
      .map(([nombre, lectura]) => anuncioLectura(nombre, lectura.filas.length, lectura.completo, dias, lectura.falloParcial)),
  };
});

// T15: conteo global de la semana, sin identificar alumnos. Si la RPC falla o no hay intentos, no se muestra.
async function IntentosBloqueados() {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("intentos_seguridad_docente", { p_dias: 7 });
  if (error) {
    console.error("panel intentos", error.code);
    return null;
  }
  const resumen = resumirIntentos(data);
  if (!resumen) return null;
  return (
    <p role="status" className="rounded-2xl border border-[#d4e1f7] bg-white px-4 py-3 text-xs leading-5 text-[#44608f]">
      {resumen}
    </p>
  );
}

function Avisos({ avisos }: { avisos: readonly string[] }) {
  if (avisos.length === 0) return null;
  return (
    <div role="status" className="space-y-1 rounded-2xl border border-[#fdba74] bg-[#fff7ed] px-4 py-3 text-xs leading-5 text-[#9a3412]">
      {avisos.map((aviso) => <p key={aviso}>{aviso}</p>)}
    </div>
  );
}

function pct(valor: number) {
  return `${Math.round(valor * 100)} %`;
}

async function VistaResumen({ seccion, persistentes, dias }: { seccion?: string; persistentes: Parametros; dias: number }) {
  const sala = await cargarSala(seccion, dias);
  if ("error" in sala) return <TarjetaError titulo="Resumen" nombre={sala.error ?? "los datos"} />;
  const { datos, practica, directorio, avisos } = sala;
  const ir = (vista: string, ancla?: string) => `${enlace(persistentes, { vista })}${ancla ? `#${ancla}` : ""}`;
  const ahora = new Date();
  const foco = focoDeClase(datos);
  const puntos: PuntoAviso[] = [];
  if (foco) {
    const fila = datos.temas.find((item) => item.tema.id === foco.tema.id);
    const partes = [fila && datos.resumen.preguntas > 0 ? `${fila.preguntas} de las ${datos.resumen.preguntas} preguntas de tu grupo` : ""];
    if (fila?.tasa !== null && fila?.tasa !== undefined) partes.push(`${pct(fila.tasa)} de acierto en prácticas`);
    puntos.push({
      titulo: `${foco.tema.nombre} es el tema que más cuesta`,
      detalle: `${partes.filter(Boolean).join(", con ")}.`.replace(/^\./, "Es el tema para la próxima clase."),
      accion: "Ver tema",
      href: ir("temas", "temas"),
    });
  }
  if (datos.resumen.sinSoporte > 0) {
    puntos.push({
      titulo: `${datos.resumen.sinSoporte} ${datos.resumen.sinSoporte === 1 ? "pregunta que el manual no cubre" : "preguntas que el manual no cubre"}`,
      detalle: "Conviene revisar si falta material o están fuera del curso.",
      accion: "Revisar",
      href: ir("temas", "vacios"),
    });
  }
  return (
    <>
      <Avisos avisos={avisos} />
      <Resumen datos={datos} practica={practica} directorio={directorio} enlace={ir} enlaceAlumno={enlaceFicha(persistentes)} />
      <AvisoSemanal clave={claveSemana(ahora)} saludo={saludo(ahora)} puntos={puntos} />
    </>
  );
}

async function VistaTemas({ seccion, dias }: { seccion?: string; dias: number }) {
  const sala = await cargarSala(seccion, dias);
  if ("error" in sala) return <TarjetaError titulo="Temas y errores" nombre={sala.error ?? "los datos"} />;
  return (
    <>
      <Avisos avisos={sala.avisos} />
      <TemasYErrores datos={sala.datos} />
    </>
  );
}

async function VistaAlumnos({ seccion, persistentes, dias }: { seccion?: string; persistentes: Parametros; dias: number }) {
  const sala = await cargarSala(seccion, dias);
  if ("error" in sala) return <TarjetaError titulo="Alumnos" nombre={sala.error ?? "los datos"} />;
  return (
    <>
      <Avisos avisos={sala.avisos} />
      <TablaAlumnos datos={sala.datos} directorio={sala.directorio} enlaceAlumno={enlaceFicha(persistentes)} />
      <ComoPidenAyuda datos={sala.datos} directorio={sala.directorio} enlaceAlumno={enlaceFicha(persistentes)} />
    </>
  );
}

async function VistaActividad({ seccion, persistentes, dias }: { seccion?: string; persistentes: Parametros; dias: number }) {
  // La tendencia siempre mira 8 semanas, aunque el periodo elegido sea más corto.
  const [sala, serie, quiz, fotos] = await Promise.all([
    cargarSala(seccion, dias),
    cargarSala(seccion, DIAS_PANEL),
    leerQuiz(INCLUIR_DEMO, seccion, dias),
    leerFotos(INCLUIR_DEMO, seccion),
  ]);
  if ("error" in sala || "error" in serie) {
    return <TarjetaError titulo="Actividad" nombre={("error" in sala ? sala.error : "error" in serie ? serie.error : null) ?? "los datos"} />;
  }
  return (
    <>
      <Avisos avisos={sala.avisos} />
      {sala.practica ? (
        <PanelPractica
          datos={sala.practica}
          nota={notaDemo(INCLUIR_DEMO, true, dias, "Esta tarjeta")}
          directorio={sala.directorio}
          enlaceAlumno={enlaceFicha(persistentes)}
        />
      ) : <TarjetaError titulo="Práctica paso a paso" nombre="la práctica paso a paso" />}
      <PanelQuizzes
        error={quiz.error}
        filas={quiz.filas}
        detalle={quiz.detalle}
        nota={notaDemo(INCLUIR_DEMO, quiz.demoAplicado, dias, "Quizzes")}
      />
      <PanelFotos
        error={fotos.error}
        errorDetalle={fotos.errorDetalle}
        filas={fotos.filas}
        errores={fotos.errores}
        nota={notaDemo(INCLUIR_DEMO, fotos.demoAplicado, DIAS_FOTO, "Fotos")}
      />
      <CalidadYTendencia datos={sala.datos} serie={serie.datos} />
      <IntentosBloqueados />
    </>
  );
}

async function VistaConversaciones({ parametros, persistentes, dias }: { parametros: Parametros; persistentes: Parametros; dias: number }) {
  const lectura = await leerTurnos(persistentes.seccion, dias);
  const conDemo = INCLUIR_DEMO;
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
  const directorio = directorioDe(await cargarAlias(
    [...ejemplos.flatMap((grupo) => grupo.ejemplos.map((ejemplo) => ejemplo.alumno)), elegida?.alumno ?? ""],
    persistentes.seccion,
  ));
  const elegidaVisible = elegida ? mostrar(directorio, elegida.alumno) : null;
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
            <p className="mt-2 text-xs leading-5 text-[#44608f]">{anuncioLectura("Turnos", lectura.filas.length, lectura.completo, dias, lectura.falloParcial)}</p>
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
                  const quien = mostrar(directorio, ejemplo.alumno);
                  return (
                    <Link
                      key={`${grupo.tema.id}-${ejemplo.sesionId}-${ejemplo.texto}`}
                      href={enlace(base, { sesion: ejemplo.sesionId })}
                      className={`block rounded-2xl px-3 py-3 transition ${activa ? "bg-[#0061ff] text-white" : "hover:bg-[#e7f0ff]"}`}
                    >
                      <span className="flex items-baseline justify-between gap-3">
                        <span className="min-w-0 truncate text-sm font-semibold">
                          {quien.nombre}
                          {quien.codigo ? <span className={`ml-2 text-[11px] font-normal tabular-nums ${activa ? "text-white/70" : "text-[#44608f]"}`}>{quien.codigo}</span> : null}
                        </span>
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
            {elegidaVisible ? (
              <h2 className="text-lg">
                <Identidad
                  nombre={elegidaVisible.nombre}
                  codigo={elegidaVisible.codigo}
                  href={elegidaVisible.codigo ? enlace(persistentes, { alumno: elegidaVisible.codigo }) : undefined}
                />
              </h2>
            ) : (
              <h2 className="text-lg font-semibold">Elige un caso</h2>
            )}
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
                    {deAlumno ? "Estudiante" : "EDÜKA"}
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

const fechaFicha = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });

function porcentaje(tasa: number | null) {
  return tasa === null ? "—" : `${Math.round(tasa * 100)} %`;
}

// Ficha de un alumno. Se llega por su código; el correo solo sirve para cruzar los datos y no se muestra.
async function VistaAlumno({ codigo, persistentes }: { codigo: string; persistentes: Parametros }) {
  const seccion = persistentes.seccion;
  const conDemo = INCLUIR_DEMO;
  const [turnos, pruebas, practicas] = await Promise.all([leerTurnos(seccion), leerPruebasDocente(seccion), leerPracticas(seccion)]);
  const correos = [
    ...turnos.filas.map((fila) => fila.alumno),
    ...pruebas.filas.map((fila) => fila.alumno),
    ...practicas.filas.map((fila) => fila.alumno),
  ];
  const alias = await cargarAlias(correos, seccion);
  const correo = correoDeCodigo(alias, codigo);
  const volver = (
    <Link href={enlace(persistentes, { vista: "alumnos" })} className="text-sm font-semibold text-[#0061ff] hover:underline">← Volver a Alumnos</Link>
  );
  if (!correo) {
    return (
      <main className="mx-auto w-full max-w-6xl space-y-4 px-8 py-8">
        {volver}
        <p className="rounded-3xl border border-[#d4e1f7] bg-white px-6 py-8 text-sm text-[#44608f]">
          No hay ningún alumno con el código {codigo} en esta sección.
        </p>
      </main>
    );
  }
  const identidad = mostrar(directorioDe(alias), correo);
  const ficha = armarFicha(turnos.filas, pruebas.filas, correo, { incluirDemo: conDemo, ventanaDias: DIAS_PANEL });
  const paso = practicas.error ? null : pasoDeAlumno(practicas.filas, correo, conDemo);
  const tiles: [string, string][] = [
    ["Preguntas al tutor", String(ficha.preguntas.length)],
    ["Acierto en prácticas", porcentaje(ficha.tasa)],
    ["Pistas / soluciones", `${ficha.pistas} / ${ficha.soluciones}`],
    ["Práctica paso a paso", paso ? `${paso.terminadas} de ${paso.practicas}` : "—"],
  ];

  return (
    <main className="scroll-thin flex-1 overflow-y-auto">
      <div className="mx-auto max-w-6xl space-y-6 px-8 py-8">
        {volver}
        <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Ficha del alumno</p>
          <div className="mt-2 text-xl"><Identidad nombre={identidad.nombre} codigo={identidad.codigo} /></div>
          <p className="mt-2 text-sm text-[#44608f]">
            Últimos {DIAS_PANEL} días.{ficha.ultimo ? ` Última actividad: ${fechaFicha.format(new Date(ficha.ultimo))}.` : " Sin actividad en este periodo."}
            {ficha.sesionReciente ? (
              <> <Link href={enlace(persistentes, { vista: "conversaciones", sesion: ficha.sesionReciente })} className="font-semibold text-[#0061ff] hover:underline">Ver la conversación más reciente</Link></>
            ) : null}
          </p>
          {(turnos.error || pruebas.error || practicas.error) && (
            <p role="alert" className="mt-2 text-sm text-[#9a3412]">Parte de los datos no se pudo leer. La ficha puede estar incompleta.</p>
          )}
        </section>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {tiles.map(([etiqueta, valor]) => (
            <div key={etiqueta} className="rounded-3xl border border-[#d4e1f7] bg-white p-5">
              <p className="text-2xl font-bold tabular-nums">{valor}</p>
              <p className="mt-1 text-sm text-[#44608f]">{etiqueta}</p>
            </div>
          ))}
        </div>

        <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Por tema</h2>
          {ficha.temas.length === 0 ? (
            <p className="mt-4 text-sm text-[#44608f]">Sin actividad por tema.</p>
          ) : (
            <table className="mt-4 w-full text-left text-sm">
              <thead><tr className="text-[#44608f]">
                <th scope="col" className="py-2 pr-4">Tema</th>
                <th scope="col" className="py-2 text-right">Preguntas</th>
                <th scope="col" className="py-2 text-right">Respuestas</th>
                <th scope="col" className="py-2 pl-6">Acierto</th>
              </tr></thead>
              <tbody>{ficha.temas.map((tema) => (
                <tr key={tema.id} className="border-t border-[#eef3fc]">
                  <td className="py-2.5 pr-4 font-semibold">{tema.nombre}</td>
                  <td className="py-2.5 text-right tabular-nums">{tema.preguntas}</td>
                  <td className="py-2.5 text-right tabular-nums">{tema.respuestas}</td>
                  <td className="py-2.5 pl-6 tabular-nums">{porcentaje(tema.tasa)}</td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </section>

        {ficha.fallos.length > 0 && (
          <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
            <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Fallos en prácticas</h2>
            <ul className="mt-4 space-y-3 text-sm">
              {ficha.fallos.slice(0, 10).map((fallo, indice) => (
                <li key={`${fallo.sesionId}-${indice}`} className="rounded-2xl bg-[#f5f8ff] px-4 py-3">
                  <p className="font-semibold">{fallo.enunciado}</p>
                  <p className="mt-1 text-[#44608f]">Eligió «{fallo.elegida}»; la correcta era «{fallo.correcta}».</p>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Preguntas recientes</h2>
          {ficha.preguntas.length === 0 ? (
            <p className="mt-4 text-sm text-[#44608f]">No hizo preguntas en este periodo.</p>
          ) : (
            <ul className="mt-4 space-y-2 text-sm">
              {ficha.preguntas.slice(0, 15).map((consulta, indice) => (
                <li key={`${consulta.sesionId}-${indice}`} className="flex items-start justify-between gap-4 border-t border-[#eef3fc] pt-2">
                  <Link href={enlace(persistentes, { vista: "conversaciones", sesion: consulta.sesionId })} className="line-clamp-2 hover:text-[#0061ff]">{consulta.texto}</Link>
                  <span className="shrink-0 text-xs text-[#44608f]">{consulta.tema.nombre} · {fechaFicha.format(new Date(consulta.creado))}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
