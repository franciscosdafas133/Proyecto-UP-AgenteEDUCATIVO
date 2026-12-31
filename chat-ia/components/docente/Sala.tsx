import Link from "next/link";
import { cache, Suspense } from "react";
import { AlumnosApoyo } from "@/components/docente/AlumnosApoyo";
import { AvisoSemanal, type PuntoAviso } from "@/components/docente/AvisoSemanal";
import { InterruptorPrueba } from "@/components/docente/InterruptorPrueba";
import { CalidadYTendencia, ComoPidenAyuda, TablaAlumnos, TemasYErrores } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { PanelFotos, PanelQuizzes } from "@/components/docente/PanelFormatos";
import { Identidad } from "@/components/docente/Identidad";
import { Refuerzo } from "@/components/docente/Refuerzo";
import { Resumen } from "@/components/docente/Resumen";
import { SelectorSeccion } from "@/components/docente/SelectorSeccion";
import FormSalir from "@/components/FormSalir";
import { cargarAlias, directorioDe, esIdAlumno, presentar } from "@/lib/alias";
import { datosPruebaActivos } from "@/lib/datos-prueba-estado";
import { armarFicha, pasoDeAlumno } from "@/lib/ficha-alumno";
import {
  fichaSinTexto, leerActivosQuiz, leerFotos, leerIntentos, leerPracticas, leerPruebasDocente, leerQuiz, leerTurnos, panelSinTexto,
} from "@/lib/leer-sala";
import { alumnosRecientes, anuncioLectura, DIAS_FOTO, DIAS_PANEL, mensajeModulo, notaDemo } from "@/lib/metricas-panel";
import { armarPanel } from "@/lib/panel";
import { armarPractica } from "@/lib/practica-panel";
import { resumirIntentos } from "@/lib/intentos-panel";
import { ultimoRefuerzo } from "@/lib/refuerzos-lectura";
import { claveSemana, focoDeClase, PERIODOS, periodoDe, saludo } from "@/lib/resumen-docente";
import { AvatarEduka, NombreEduka } from "@/components/Marca";

// Por ahora se trabaja con las cuentas demo: el panel siempre las incluye (antes había una casilla).
const INCLUIR_DEMO = true;

type Parametros = { vista?: string; seccion?: string; alumno?: string; periodo?: string };
/** Dónde vive la sala y de quién es. Con `docente`, el equipo la mira a nombre de ella; sin él, manda su sesión. */
type Contexto = { ruta: string; docente?: string; persistentes: Parametros };
type Vista = "resumen" | "temas" | "alumnos" | "actividad" | "alumno";

const PESTANAS = [
  ["resumen", "Resumen"],
  ["temas", "Temas y errores"],
  ["alumnos", "Alumnos"],
  ["actividad", "Actividad"],
] as const;

function enlace(ruta: string, base: Parametros, cambios: Parametros) {
  const todo = { ...base, ...cambios };
  const query = new URLSearchParams();
  for (const [clave, valor] of Object.entries(todo)) if (valor) query.set(clave, valor);
  const texto = query.toString();
  return texto ? `${ruta}?${texto}` : ruta;
}

function vistaDe(parametros: Parametros, idAlumno: string | undefined): Vista {
  if (idAlumno) return "alumno";
  if (parametros.vista === "temas" || parametros.vista === "alumnos" || parametros.vista === "actividad") return parametros.vista;
  return "resumen";
}

/** La sala. Con `usuario` es la de la docente que entró; sin él, el equipo la mira y no puede cambiar nada. */
export async function Sala({ ruta, usuario, docente, secciones, errorSecciones, seccion, busqueda }: {
  ruta: string;
  usuario?: string;
  docente?: string;
  secciones: { id: string; nombre: string }[];
  errorSecciones: boolean;
  /** `null`: la que se pidió no existe. */
  seccion: string | null | undefined;
  busqueda: Omit<Parametros, "seccion">;
}) {
  const parametros: Parametros = { ...busqueda, seccion: seccion ?? undefined };
  const idAlumno = esIdAlumno(parametros.alumno) ? parametros.alumno : undefined;
  const vista = vistaDe(parametros, idAlumno);
  const periodo = periodoDe(parametros.periodo);
  // El periodo por omisión (7 días) no va en la dirección.
  const persistentes: Parametros = { seccion: parametros.seccion, periodo: periodo.id === PERIODOS[0].id ? undefined : periodo.id };
  const contexto: Contexto = { ruta, docente, persistentes };
  const ocultos = {
    vista: vista === "resumen" || vista === "alumno" ? undefined : vista,
    periodo: persistentes.periodo,
  };
  const pestana = vista === "alumno" ? "alumnos" : vista;
  // El equipo no tiene interruptor, y la ficha de un alumno no lo muestra.
  const datosPrueba = usuario && vista !== "alumno" ? await datosPruebaActivos(usuario) ?? false : false;
  // Al equipo la cabecera y el título se los pone el marco de /desarrollador.
  const Barra = usuario ? "header" : "div";

  return (
    <div className={`flex ${usuario ? "h-dvh " : ""}flex-col bg-[#f5f8ff] text-[#00286b]`} style={{ fontFamily: "var(--font-body)" }}>
      <Barra className={`flex flex-wrap items-center justify-between gap-4 border-b border-[#d4e1f7] bg-white ${usuario ? "px-6" : "px-4 sm:px-6"} py-3`}>
        {usuario && (
          <div className="flex items-center gap-3">
            <AvatarEduka className="h-12 w-12" />
            <div>
              <NombreEduka tono="navy" className="h-4" />
              <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
                Sala del docente
              </h1>
            </div>
          </div>
        )}
        <nav className={`flex flex-wrap ${usuario ? "rounded-full" : "rounded-3xl"} bg-[#eef3fc] p-1 text-sm font-semibold`} aria-label={usuario ? "Vistas" : "Vistas de la sala"}>
          {PESTANAS.map(([clave, nombre]) => (
            <Link
              key={clave}
              href={enlace(ruta, persistentes, { vista: clave === "resumen" ? undefined : clave })}
              aria-current={pestana === clave ? "page" : undefined}
              className={`rounded-full px-4 ${usuario ? "py-1.5" : "py-3"} transition ${pestana === clave ? "bg-[#0061ff] text-white" : "text-[#00286b] hover:bg-white"}`}
            >
              {nombre}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          <SelectorSeccion ruta={ruta} todas={usuario ? "Todas mis secciones" : "Elige una sección"} secciones={secciones} seleccion={seccion ?? ""} invalida={seccion === null} ocultos={ocultos} />
          {/* Misma salida que el chat del alumno: cierra la sesión y vuelve al login. */}
          {usuario && (
            <FormSalir>
              <button
                type="submit"
                className="rounded-full border border-[#d4e1f7] px-4 py-1.5 text-sm font-semibold text-[#00286b] transition hover:border-[#0061ff] hover:text-[#0061ff]"
              >
                Salir
              </button>
            </FormSalir>
          )}
        </div>
      </Barra>

      {docente && (
        <p role="note" className="bg-[#0e1f45] px-4 py-2.5 text-sm leading-5 text-white sm:px-6">
          <b>Así lo ve la docente de esta sección.</b> Los nombres son los que EDÜKA le muestra a ella.
        </p>
      )}

      {errorSecciones || seccion === null ? (
        <main className="p-8 text-sm text-[#44608f]">
          {errorSecciones ? `No se pudieron cargar ${usuario ? "tus" : "las"} secciones. Intenta recargar la página.` : "La sección solicitada no está disponible."}
        </main>
      ) : !usuario && !docente ? (
        <main className="p-8 text-sm text-[#44608f]">
          {secciones.length > 0 ? "Elige una sección para ver lo que ve su docente." : "Todavía no hay secciones creadas."}
        </main>
      ) : vista === "alumno" && idAlumno ? (
        <VistaAlumno id={idAlumno} contexto={contexto} />
      ) : (
        <main className="scroll-thin flex-1 overflow-y-auto">
          <div className={`mx-auto max-w-6xl space-y-5 ${usuario ? "px-8" : "px-4 sm:px-8"} py-6`}>
            {vista === "resumen" && (
              <section className="flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-[#0061ff] bg-white p-6" aria-labelledby="prueba-entrada-titulo">
                <div className="max-w-2xl">
                  <p className="text-xs font-bold uppercase tracking-widest text-[#0061ff]">Antes de la primera clase</p>
                  <h2 id="prueba-entrada-titulo" className="mt-1 text-lg font-bold">Revise la prueba de entrada</h2>
                  <p className="mt-1 text-sm leading-6 text-[#44608f]">
                    Véala tal como la verán sus alumnos, con las versiones A y B, y díganos si el contenido y el diseño están bien.
                  </p>
                </div>
                {/* El equipo ve la misma tarjeta, sin enlace: la revisión es de la cuenta docente. */}
                {usuario ? (
                  <Link href="/docente/prueba" className="rounded-full bg-[#0061ff] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0050d4]">
                    Revisar la prueba
                  </Link>
                ) : (
                  <span className="rounded-full bg-[#d4e1f7] px-5 py-2.5 text-sm font-semibold text-[#44608f]">Revisar la prueba</span>
                )}
              </section>
            )}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="mr-1 text-[#44608f]">Periodo</span>
                {PERIODOS.map((item) => (
                  <Link
                    key={item.id}
                    href={enlace(ruta, { ...persistentes, vista: vista === "resumen" ? undefined : vista }, { periodo: item.id === PERIODOS[0].id ? undefined : item.id })}
                    aria-current={periodo.id === item.id ? "true" : undefined}
                    className={`rounded-full px-4 py-1.5 font-semibold transition ${periodo.id === item.id ? "bg-[#0e1f45] text-white" : "border border-[#d4e1f7] bg-white hover:border-[#0061ff]"}`}
                  >
                    {item.nombre}
                  </Link>
                ))}
              </div>
              {usuario && <InterruptorPrueba activo={datosPrueba} />}
            </div>
            <Suspense key={`${vista}-${seccion ?? ""}-${periodo.id}`} fallback={<Cargando />}>
              {vista === "resumen" ? <VistaResumen contexto={contexto} dias={periodo.dias} unica={secciones.length === 1 ? secciones[0].id : undefined} datosPrueba={datosPrueba} />
                : vista === "temas" ? <VistaTemas contexto={contexto} dias={periodo.dias} />
                  : vista === "alumnos" ? <VistaAlumnos contexto={contexto} dias={periodo.dias} />
                    : <VistaActividad contexto={contexto} dias={periodo.dias} />}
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

function enlaceFicha({ ruta, persistentes }: Contexto) {
  return (id: string) => enlace(ruta, persistentes, { alumno: id });
}

// Lo que comparten Resumen, Temas y errores, Alumnos y Actividad. Una sola lectura por petición.
const cargarSala = cache(async (seccion: string | undefined, dias: number, docente?: string) => {
  const ahora = new Date();
  const [turnos, pruebas, practicas, activos] = await Promise.all([
    leerTurnos(seccion, dias, docente),
    leerPruebasDocente(seccion, dias, docente),
    leerPracticas(seccion, dias, docente),
    leerActivosQuiz(INCLUIR_DEMO, seccion, docente),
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
  const datos = panelSinTexto(armarPanel(turnos.filas, pruebas.filas, {
    incluirDemo: INCLUIR_DEMO,
    ahora,
    ventanaDias: dias,
    activosExtra: [...extra],
    incluyeQuiz: activos.ok,
    avisoActivos: practicas.error ? "La práctica paso a paso no entró: falló su lectura" : undefined,
  }));
  const practica = practicas.error ? null : armarPractica(practicas.filas, { incluirDemo: INCLUIR_DEMO });
  const alias = await cargarAlias(
    [
      ...datos.alumnos.map((fila) => fila.alumno),
      ...datos.ayuda.alumnosSolucion.map((fila) => fila.alumno),
      ...(practica?.alumnosAyuda.map((fila) => fila.alumno) ?? []),
    ],
    seccion,
    docente,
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
async function IntentosBloqueados({ docente }: { docente?: string }) {
  const { data, error } = await leerIntentos(docente);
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

/** Lo marcado en el tema de la próxima clase. El equipo solo lo lee: la base no le deja marcar ni deshacer. */
async function RefuerzoDelTema({ seccion, tema, soloLeer, datosPrueba }: { seccion?: string; tema: string; soloLeer: boolean; datosPrueba: boolean }) {
  const marca = seccion ? await ultimoRefuerzo(seccion, tema, soloLeer) : null;
  if (soloLeer) return marca && <p className="text-sm font-semibold">Trabajado el {marca.dia}</p>;
  return <Refuerzo key={`${seccion ?? ""}-${tema}`} seccion={seccion} tema={tema} marca={marca} datosPrueba={datosPrueba} />;
}

/** `unica`: la sección de quien tiene una sola, aunque no la haya elegido. */
async function VistaResumen({ contexto, dias, unica, datosPrueba }: { contexto: Contexto; dias: number; unica?: string; datosPrueba: boolean }) {
  const sala = await cargarSala(contexto.persistentes.seccion, dias, contexto.docente);
  if ("error" in sala) return <TarjetaError titulo="Resumen" nombre={sala.error ?? "los datos"} />;
  const { datos, avisos } = sala;
  const ir = (vista: string, ancla?: string) => `${enlace(contexto.ruta, contexto.persistentes, { vista })}${ancla ? `#${ancla}` : ""}`;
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
      <Resumen datos={datos} enlace={ir} refuerzo={foco && (
        <RefuerzoDelTema seccion={contexto.persistentes.seccion ?? unica} tema={foco.tema.id} soloLeer={Boolean(contexto.docente)} datosPrueba={datosPrueba} />
      )} />
      {/* Le habla a la docente: al equipo no le sale. */}
      {!contexto.docente && <AvisoSemanal clave={claveSemana(ahora)} saludo={saludo(ahora)} puntos={puntos} />}
    </>
  );
}

async function VistaTemas({ contexto, dias }: { contexto: Contexto; dias: number }) {
  const sala = await cargarSala(contexto.persistentes.seccion, dias, contexto.docente);
  if ("error" in sala) return <TarjetaError titulo="Temas y errores" nombre={sala.error ?? "los datos"} />;
  return (
    <>
      <Avisos avisos={sala.avisos} />
      <TemasYErrores datos={sala.datos} />
    </>
  );
}

async function VistaAlumnos({ contexto, dias }: { contexto: Contexto; dias: number }) {
  const sala = await cargarSala(contexto.persistentes.seccion, dias, contexto.docente);
  if ("error" in sala) return <TarjetaError titulo="Alumnos" nombre={sala.error ?? "los datos"} />;
  return (
    <>
      <Avisos avisos={sala.avisos} />
      <AlumnosApoyo datos={sala.datos} practica={sala.practica} directorio={sala.directorio} enlaceAlumno={enlaceFicha(contexto)} />
      <TablaAlumnos datos={sala.datos} directorio={sala.directorio} enlaceAlumno={enlaceFicha(contexto)} />
      <ComoPidenAyuda datos={sala.datos} directorio={sala.directorio} enlaceAlumno={enlaceFicha(contexto)} />
    </>
  );
}

async function VistaActividad({ contexto, dias }: { contexto: Contexto; dias: number }) {
  // La tendencia siempre mira 8 semanas, aunque el periodo elegido sea más corto.
  const { docente, persistentes: { seccion } } = contexto;
  const [sala, serie, quiz, fotos] = await Promise.all([
    cargarSala(seccion, dias, docente),
    cargarSala(seccion, DIAS_PANEL, docente),
    leerQuiz(INCLUIR_DEMO, seccion, dias, docente),
    leerFotos(INCLUIR_DEMO, seccion, docente),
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
          enlaceAlumno={enlaceFicha(contexto)}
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
      <IntentosBloqueados docente={contexto.docente} />
    </>
  );
}

const fechaFicha = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });

function porcentaje(tasa: number | null) {
  return tasa === null ? "—" : `${Math.round(tasa * 100)} %`;
}

// Ficha de un alumno. Se llega por el id de su cuenta; el correo sirve para cruzar los datos.
async function VistaAlumno({ id, contexto }: { id: string; contexto: Contexto }) {
  const { ruta, docente, persistentes } = contexto;
  const seccion = persistentes.seccion;
  const conDemo = INCLUIR_DEMO;
  const [turnos, pruebas, practicas] = await Promise.all([
    leerTurnos(seccion, DIAS_PANEL, docente), leerPruebasDocente(seccion, DIAS_PANEL, docente), leerPracticas(seccion, DIAS_PANEL, docente),
  ]);
  const correos = [
    ...turnos.filas.map((fila) => fila.alumno),
    ...pruebas.filas.map((fila) => fila.alumno),
    ...practicas.filas.map((fila) => fila.alumno),
  ];
  const alias = await cargarAlias(correos, seccion, docente);
  const correo = alias.find((fila) => fila.alumno === id)?.correo;
  const volver = (
    <Link href={enlace(ruta, persistentes, { vista: "alumnos" })} className="text-sm font-semibold text-[#0061ff] hover:underline">← Volver a Alumnos</Link>
  );
  if (!correo) {
    return (
      <main className="mx-auto w-full max-w-6xl space-y-4 px-8 py-8">
        {volver}
        <p className="rounded-3xl border border-[#d4e1f7] bg-white px-6 py-8 text-sm text-[#44608f]">
          No encontramos a ese alumno en esta sección.
        </p>
      </main>
    );
  }
  const identidad = presentar(directorioDe(alias), correo);
  const ficha = fichaSinTexto(armarFicha(turnos.filas, pruebas.filas, correo, { incluirDemo: conDemo, ventanaDias: DIAS_PANEL }));
  const paso = practicas.error ? null : pasoDeAlumno(practicas.filas, correo, conDemo);
  const tiles: [string, string][] = [
    ["Preguntas al tutor", String(ficha.preguntas.length)],
    ["Acierto en prácticas", porcentaje(ficha.tasa)],
    ["Pistas / soluciones", `${ficha.pistas} / ${ficha.soluciones}`],
    ["Práctica paso a paso", paso ? `${paso.terminadas} de ${paso.practicas}` : "—"],
  ];

  return (
    <main className="scroll-thin flex-1 overflow-y-auto">
      <div className={`mx-auto max-w-6xl space-y-6 ${docente ? "px-4 sm:px-8" : "px-8"} py-8`}>
        {volver}
        <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Ficha del alumno</p>
          <div className="mt-2 text-xl"><Identidad {...identidad} /></div>
          <p className="mt-2 text-sm text-[#44608f]">
            Últimos {DIAS_PANEL} días.{ficha.ultimo ? ` Última actividad: ${fechaFicha.format(new Date(ficha.ultimo))}` : " Sin actividad en este periodo."}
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
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead><tr className="text-[#44608f]">
                  <th scope="col" className="py-2 pr-4">Tema</th>
                  <th scope="col" className="py-2 text-right">Preguntas</th>
                  <th scope="col" className="py-2 pl-4 text-right">Respuestas</th>
                  <th scope="col" className="py-2 pl-6">Acierto</th>
                </tr></thead>
                <tbody>{ficha.temas.map((tema) => (
                  <tr key={tema.id} className="border-t border-[#eef3fc]">
                    <td className="py-2.5 pr-4 font-semibold">{tema.nombre}</td>
                    <td className="py-2.5 text-right tabular-nums">{tema.preguntas}</td>
                    <td className="py-2.5 pl-4 text-right tabular-nums">{tema.respuestas}</td>
                    <td className="py-2.5 pl-6 tabular-nums">{porcentaje(tema.tasa)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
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
          <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>Temas de sus preguntas recientes</h2>
          {ficha.preguntas.length === 0 ? (
            <p className="mt-4 text-sm text-[#44608f]">No hizo preguntas en este periodo.</p>
          ) : (
            <ul className="mt-4 space-y-2 text-sm">
              {ficha.preguntas.slice(0, 15).map((consulta, indice) => (
                <li key={`${consulta.sesionId}-${indice}`} className="flex items-start justify-between gap-4 border-t border-[#eef3fc] pt-2">
                  <span>{consulta.tema.nombre}</span>
                  <span className="shrink-0 text-xs text-[#44608f]">{fechaFicha.format(new Date(consulta.creado))}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
