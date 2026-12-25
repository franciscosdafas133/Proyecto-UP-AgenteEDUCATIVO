import Link from "next/link";
import { redirect } from "next/navigation";
import {
  Aviso, Cifras, cuantos, Ejercicios, Encuesta, Entregas, ERROR, Hilo, ListaConversaciones, Pagina, Paginas, Pastillas, PorCorregir, Preguntas, Quienes, Tarjeta, Ultimos,
} from "@/components/desarrollador/Vistas";
import { armarConversaciones, escribieron, filtrar, nombreAlumno, opcionesDeFiltro, POR_PAGINA, SENALES, turnoQueCumple } from "@/lib/desarrollador";
import {
  esEquipo, leerAlumnos, leerEncuesta, leerEntregas, leerHiloEquipo, leerInicio, leerMarcadas, leerNombres, leerPractica, leerPulsoMensajes, leerQuizEquipo, leerTurnosEquipo,
} from "@/lib/desarrollador-datos";

const CLAVES = ["pestana", "ensayos", "senal", "error", "tema", "version", "marcadas", "resueltas", "pagina", "quiz", "sesion"] as const;
type Parametros = Partial<Record<(typeof CLAVES)[number], string>>;

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function enlace(base: Parametros, cambios: Parametros = {}) {
  const query = new URLSearchParams(Object.entries({ ...base, ...cambios }).filter(([, valor]) => valor));
  return query.size ? `/desarrollador?${query}` : "/desarrollador";
}

const numero = (valor: string | undefined) => Math.min(10_000, Math.max(1, Math.trunc(Number(valor)) || 1));
const VISTAS: Record<string, (props: { p: Parametros }) => Promise<React.ReactNode>> = {
  conversaciones: VistaConversaciones, encuesta: VistaEncuesta, practica: VistaPractica, corregir: VistaCorregir,
};

export default async function Desarrollador({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  if (!(await esEquipo())) redirect("/");
  const crudos = await searchParams;
  const p: Parametros = Object.fromEntries(CLAVES.flatMap((clave) => typeof crudos[clave] === "string" ? [[clave, crudos[clave]]] : []));
  const Vista = Object.hasOwn(VISTAS, p.pestana ?? "") ? VISTAS[p.pestana!] : VistaInicio;
  return <Pagina>{p.sesion ? <VistaHilo p={p} sesion={p.sesion} /> : <Vista p={p} />}</Pagina>;
}

function Cuentas({ base, ensayos }: { base: Parametros; ensayos: boolean }) {
  return <Quienes ensayos={ensayos} alumnos={enlace(base)} pruebas={enlace(base, { ensayos: "1" })} />;
}

async function VistaInicio({ p }: { p: Parametros }) {
  const ensayos = p.ensayos === "1";
  const [alumnos, inicio, nombres] = await Promise.all([leerAlumnos(), leerInicio(ensayos), leerNombres()]);
  const suyos = alumnos?.filter((fila) => fila.ensayo === ensayos);
  const conversaciones = (senal: string) => enlace({ pestana: "conversaciones", ensayos: p.ensayos, senal });
  const escribio = (periodo: string) => `/desarrollador/alumnos?${ensayos ? "ensayos=1&" : ""}escribio=${periodo}`;
  return (
    <>
      <Cuentas base={{}} ensayos={ensayos} />
      <Tarjeta titulo="Quiénes escribieron">
        {!suyos ? <Aviso error texto={ERROR} /> : (
          <Cifras cifras={[
            { texto: "en los últimos 10\u00a0minutos", total: escribieron(suyos, "10m").length, href: escribio("10m") },
            { texto: "hoy", total: escribieron(suyos, "hoy").length, href: escribio("hoy") },
          ]} />
        )}
      </Tarjeta>
      <Tarjeta titulo="Pendiente" ayuda="Las tres primeras cuentan conversaciones; la última, respuestas marcadas por el equipo.">
        {!inicio ? <Aviso error texto={ERROR} /> : (
          <Cifras cifras={[
            { texto: "con pulgar abajo", total: inicio.pulgar, href: conversaciones("pulgar") },
            { texto: "con errores de la IA por revisar", total: inicio.revisar, href: conversaciones("revisar") },
            { texto: "con respuestas sin respaldo", total: inicio.respaldo, href: conversaciones("respaldo") },
            { texto: inicio.marcas === 1 ? "marca por corregir" : "marcas por corregir", total: inicio.marcas, href: enlace({ pestana: "corregir", ensayos: p.ensayos }) },
          ]} />
        )}
      </Tarjeta>
      <Tarjeta titulo="Últimos mensajes">
        {!inicio ? <Aviso error texto={ERROR} /> : inicio.ultimos.length === 0 ? <Aviso texto="Todavía no hay mensajes." /> : <Ultimos filas={inicio.ultimos} nombres={nombres} />}
      </Tarjeta>
    </>
  );
}

function Elegir({ nombre, clave, valor, opciones }: { nombre: string; clave: string; valor?: string; opciones: [string, string][] }) {
  return (
    <label className="min-w-0 text-sm text-[#44608f]">
      {nombre}
      <span className="relative mt-1 block">
        <select name={clave} defaultValue={valor ?? ""} className="block h-11 w-full appearance-none rounded-xl border border-[#d4e1f7] bg-white pl-3 pr-9 text-sm text-[#00286b]">
          <option value="">Sin filtrar</option>
          {opciones.map(([id, texto]) => <option key={id} value={id}>{texto}</option>)}
        </select>
        <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#44608f]">
          <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    </label>
  );
}

async function VistaConversaciones({ p }: { p: Parametros }) {
  const { ensayos, senal, error, tema, version, marcadas } = p;
  const filtro = { senal, error, tema, version, marcadas };
  // Antes que la lista: lo que llegue mientras se lee sale como nuevo.
  const mensajes = await leerPulsoMensajes(ensayos === "1");
  const [lectura, nombres] = await Promise.all([leerTurnosEquipo(ensayos === "1"), leerNombres()]);
  const todas = armarConversaciones(lectura.filas);
  const opciones = opcionesDeFiltro(todas);
  const lista = filtrar(todas, filtro);
  const pagina = numero(p.pagina);
  const visibles = lista.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA);
  const base = { pestana: "conversaciones", ensayos, ...filtro };
  const puestos = Object.values(filtro).filter(Boolean).length;
  return (
    <>
      <Cuentas base={{ pestana: "conversaciones" }} ensayos={ensayos === "1"} />
      <Tarjeta titulo="Conversaciones" ayuda="De la más reciente a la más antigua.">
        <details key={enlace(base)} className="group">
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-xl border border-[#d4e1f7] px-4 text-sm font-semibold hover:border-[#0061ff] [&::-webkit-details-marker]:hidden">
            Filtrar{puestos > 0 && <span className="rounded-full bg-[#0061ff] px-2 py-0.5 text-xs text-white">{cuantos(puestos, "filtro", "filtros")}</span>}
            <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="h-4 w-4 group-open:rotate-180">
              <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </summary>
          <form action="/desarrollador" className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <input type="hidden" name="pestana" value="conversaciones" />
            {ensayos === "1" && <input type="hidden" name="ensayos" value="1" />}
            <Elegir nombre="Señal" clave="senal" valor={senal} opciones={Object.entries(SENALES)} />
            <Elegir nombre="Tipo de error" clave="error" valor={error} opciones={opciones.errores} />
            <Elegir nombre="Tema" clave="tema" valor={tema} opciones={opciones.temas} />
            <Elegir nombre="Versión" clave="version" valor={version} opciones={opciones.versiones} />
            <label className="flex min-h-11 items-center gap-2 self-end text-sm">
              <input type="checkbox" name="marcadas" value="1" defaultChecked={marcadas === "1"} className="h-4 w-4" /> Solo marcadas
            </label>
            <div className="flex items-center gap-4 self-end">
              <button type="submit" className="min-h-11 rounded-xl bg-[#0061ff] px-5 text-sm font-semibold text-white hover:bg-[#0050d4]">Aplicar</button>
            </div>
          </form>
        </details>
        {puestos > 0 && <Link href={enlace({ pestana: "conversaciones", ensayos })} className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">Quitar filtros</Link>}
        {/* pb-16: el aviso de mensajes nuevos no tapa las páginas del final. */}
        <div className="mt-3 scroll-mt-4 pb-16" data-mensajes={mensajes}>
          {lectura.error ? <Aviso error texto={ERROR} /> : (
            <>
              {!lectura.completo && <Aviso error texto="No se leyeron todas: faltan las conversaciones más antiguas." />}
              <p role="status" className="text-sm text-[#44608f]">{lista.length} de {cuantos(todas.length, "conversación", "conversaciones")}</p>
              {visibles.length === 0
                ? <Aviso texto={todas.length === 0 ? "Todavía no hay conversaciones." : "Ninguna conversación coincide con estos filtros."} />
                : <ListaConversaciones lista={visibles} nombres={nombres} enlace={(conversacion) =>
                  `${enlace({ ...base, pagina: p.pagina }, { sesion: conversacion.sesionId })}#t-${turnoQueCumple(conversacion, filtro)}`} />}
              <Paginas pagina={pagina} hayMas={lista.length > pagina * POR_PAGINA} enlace={(n) => enlace(base, { pagina: String(n) })} />
            </>
          )}
        </div>
      </Tarjeta>
    </>
  );
}

async function VistaHilo({ p, sesion }: { p: Parametros; sesion: string }) {
  const [lectura, nombres] = await Promise.all([UUID.test(sesion) ? leerHiloEquipo(sesion) : null, leerNombres()]);
  const conversacion = armarConversaciones(lectura?.filas ?? []).at(0);
  return (
    <>
      <Link href={enlace(p, { pestana: "conversaciones", sesion: undefined })} className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">← Volver a las conversaciones</Link>
      <h2 className="break-words text-lg font-bold">
        {conversacion ? <Link href={`/desarrollador/alumnos/${conversacion.alumno}`} className="inline-flex min-h-11 items-center underline decoration-[#d4e1f7] underline-offset-4 hover:decoration-[#0061ff]">{nombreAlumno(conversacion, nombres)}</Link> : "Conversación"}
      </h2>
      {lectura?.error ? <Aviso error texto={ERROR} />
        : conversacion ? <Hilo conversacion={conversacion} /> : <Aviso texto="Esta conversación no existe o no tiene mensajes." />}
    </>
  );
}

async function VistaEncuesta({ p }: { p: Parametros }) {
  const ensayos = p.ensayos === "1";
  const [filas, nombres] = await Promise.all([leerEncuesta(ensayos), leerNombres()]);
  return (
    <>
      <Cuentas base={{ pestana: "encuesta" }} ensayos={ensayos} />
      {!filas ? <Aviso error texto={ERROR} /> : filas.length === 0 ? <Aviso texto="Todavía no hay una encuesta cargada." />
        : filas.map((fila) => <Encuesta key={fila.momento} fila={fila} nombres={nombres} ensayos={ensayos} />)}
    </>
  );
}

async function VistaPractica({ p }: { p: Parametros }) {
  const ensayos = p.ensayos === "1";
  const base: Parametros = { pestana: "practica", ensayos: p.ensayos, pagina: p.pagina, quiz: p.quiz };
  const [pagina, paginaQuiz] = [numero(p.pagina), numero(p.quiz)];
  const [practica, quiz, entregas, nombres] = await Promise.all([
    leerPractica(ensayos, pagina), leerQuizEquipo(ensayos, paginaQuiz), leerEntregas(ensayos), leerNombres(),
  ]);
  return (
    <>
      <Cuentas base={{ pestana: "practica" }} ensayos={ensayos} />
      <Tarjeta titulo="Práctica paso a paso, por ejercicio" ayuda="La ayuda 4 muestra la solución. «Se detuvieron aquí» cuenta las prácticas sin terminar, según el último paso guardado.">
        {!practica ? <Aviso error texto={ERROR} /> : practica.filas.length === 0 ? <Aviso texto="No hay prácticas." /> : <Ejercicios filas={practica.filas} />}
        <Paginas pagina={pagina} hayMas={practica?.hayMas ?? false} enlace={(n) => enlace(base, { pagina: String(n) })} />
      </Tarjeta>
      <Tarjeta titulo="Quiz, por pregunta" ayuda="Solo quizzes entregados. El acierto son los puntos obtenidos sobre los posibles en lo que se respondió.">
        {!quiz ? <Aviso error texto={ERROR} /> : quiz.filas.length === 0 ? <Aviso texto="No hay quizzes entregados." /> : <Preguntas filas={quiz.filas} />}
        <Paginas pagina={paginaQuiz} hayMas={quiz?.hayMas ?? false} enlace={(n) => enlace(base, { quiz: String(n) })} />
      </Tarjeta>
      <Tarjeta titulo="Quién entregó la prueba" ayuda="Los puntajes están en «Prueba de entrada».">
        {!entregas ? <Aviso error texto={ERROR} /> : entregas.length === 0 ? <Aviso texto="Nadie la ha entregado." /> : <Entregas filas={entregas} nombres={nombres} />}
      </Tarjeta>
    </>
  );
}

async function VistaCorregir({ p }: { p: Parametros }) {
  const [ensayos, resueltas, pagina] = [p.ensayos === "1", p.resueltas === "1", numero(p.pagina)];
  const base: Parametros = { pestana: "corregir", ensayos: p.ensayos, resueltas: p.resueltas };
  const [marcadas, nombres] = await Promise.all([leerMarcadas(ensayos, resueltas, pagina), leerNombres()]);
  return (
    <>
      <Cuentas base={{ pestana: "corregir" }} ensayos={ensayos} />
      <Tarjeta titulo="Por corregir" ayuda="Respuestas del tutor que marcó el equipo.">
        <Pastillas nombre="Estado" opciones={[
          { texto: "Faltan resolver", href: enlace(base, { resueltas: undefined }), activa: !resueltas },
          { texto: "Resueltas", href: enlace(base, { resueltas: "1" }), activa: resueltas },
        ]} />
        <div className="mt-4">
          {!marcadas ? <Aviso error texto={ERROR} />
            : marcadas.filas.length === 0 ? <Aviso texto={resueltas ? "No hay marcas resueltas." : "No hay nada por corregir."} />
              : <PorCorregir filas={marcadas.filas} nombres={nombres} />}
          <Paginas pagina={pagina} hayMas={marcadas?.hayMas ?? false} enlace={(n) => enlace(base, { pagina: String(n) })} />
        </div>
      </Tarjeta>
    </>
  );
}
