import Link from "next/link";
import { redirect } from "next/navigation";
import {
  Aviso, Ejercicios, Encuesta, Entregas, Hilo, ListaConversaciones, Paginas, PorCorregir, Preguntas, Tarjeta,
} from "@/components/desarrollador/Vistas";
import FormSalir from "@/components/FormSalir";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import { armarConversaciones, filtrar, nombreAlumno, opcionesDeFiltro, POR_PAGINA, SENALES } from "@/lib/desarrollador";
import {
  esEquipo, leerEncuesta, leerEntregas, leerHiloEquipo, leerMarcadas, leerPractica, leerQuizEquipo, leerTurnosEquipo,
} from "@/lib/desarrollador-datos";

const PESTANAS = [
  ["conversaciones", "Conversaciones"],
  ["encuesta", "Encuesta"],
  ["practica", "Práctica y quiz"],
  ["corregir", "Por corregir"],
] as const;

const CLAVES = ["pestana", "ensayos", "senal", "error", "tema", "version", "marcadas", "pagina", "quiz", "sesion"] as const;
type Parametros = Partial<Record<(typeof CLAVES)[number], string>>;

const ERROR = "No se pudieron leer estos datos. No significa que no haya: falló la lectura. Recarga la página.";
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function enlace(base: Parametros, cambios: Parametros = {}) {
  const query = new URLSearchParams(Object.entries({ ...base, ...cambios }).filter(([, valor]) => valor));
  return query.size ? `/desarrollador?${query}` : "/desarrollador";
}

const numero = (valor: string | undefined) => Math.min(10_000, Math.max(1, Math.trunc(Number(valor)) || 1));

export default async function Desarrollador({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  if (!(await esEquipo())) redirect("/");
  const crudos = await searchParams;
  const p: Parametros = Object.fromEntries(CLAVES.flatMap((clave) => typeof crudos[clave] === "string" ? [[clave, crudos[clave]]] : []));
  const pestana = PESTANAS.find(([clave]) => clave === p.pestana)?.[0] ?? "conversaciones";

  return (
    <div className="min-h-dvh bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#d4e1f7] bg-white px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <AvatarEduka className="h-12 w-12" />
          <div>
            <NombreEduka tono="navy" className="h-4" />
            <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>Vista del desarrollador</h1>
          </div>
        </div>
        <nav className="flex flex-wrap rounded-3xl bg-[#eef3fc] p-1 text-sm font-semibold" aria-label="Vistas">
          {PESTANAS.map(([clave, nombre]) => (
            <Link
              key={clave}
              href={enlace({ pestana: clave === "conversaciones" ? undefined : clave })}
              aria-current={pestana === clave ? "page" : undefined}
              className={`inline-flex min-h-11 items-center rounded-full px-4 transition ${pestana === clave ? "bg-[#0061ff] text-white" : "text-[#00286b] hover:bg-white"}`}
            >
              {nombre}
            </Link>
          ))}
        </nav>
        <FormSalir>
          <button type="submit" className="min-h-11 rounded-full border border-[#d4e1f7] px-4 text-sm font-semibold transition hover:border-[#0061ff] hover:text-[#0061ff]">Salir</button>
        </FormSalir>
      </header>
      <main className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-8">
        {pestana === "encuesta" ? <VistaEncuesta />
          : pestana === "practica" ? <VistaPractica p={p} />
            : pestana === "corregir" ? <VistaCorregir p={p} />
              : p.sesion ? <VistaHilo p={p} sesion={p.sesion} /> : <VistaConversaciones p={p} />}
      </main>
    </div>
  );
}

/** Los ensayos y las cuentas de prueba se miran aparte: nunca se suman a los de los alumnos. */
function Quienes({ base, ensayos }: { base: Parametros; ensayos: boolean }) {
  return (
    <nav aria-label="Cuentas" className="flex flex-wrap gap-2 text-sm">
      {[["Alumnos", undefined], ["Ensayos y cuentas de prueba", "1"]].map(([nombre, valor]) => {
        const activo = ensayos === (valor === "1");
        return (
          <Link key={nombre} href={enlace(base, { ensayos: valor })} aria-current={activo ? "true" : undefined}
            className={`inline-flex min-h-11 items-center rounded-full px-4 font-semibold ${activo ? "bg-[#0e1f45] text-white" : "border border-[#d4e1f7] bg-white hover:border-[#0061ff]"}`}>
            {nombre}
          </Link>
        );
      })}
    </nav>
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
  const lectura = await leerTurnosEquipo(ensayos === "1");
  const todas = armarConversaciones(lectura.filas);
  const opciones = opcionesDeFiltro(todas);
  const lista = filtrar(todas, filtro);
  const pagina = numero(p.pagina);
  const visibles = lista.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA);
  const base = { ensayos, ...filtro };
  return (
    <>
      <Quienes base={{}} ensayos={ensayos === "1"} />
      <Tarjeta titulo="Conversaciones" ayuda="De la más reciente a la más antigua. Cada alumno sale con un número que no cambia.">
        <form action="/desarrollador" key={enlace(base)} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {ensayos === "1" && <input type="hidden" name="ensayos" value="1" />}
          <Elegir nombre="Señal" clave="senal" valor={senal} opciones={Object.entries(SENALES)} />
          <Elegir nombre="Tipo de error" clave="error" valor={error} opciones={opciones.errores} />
          <Elegir nombre="Tema" clave="tema" valor={tema} opciones={opciones.temas} />
          <Elegir nombre="Versión" clave="version" valor={version} opciones={opciones.versiones} />
          <label className="flex min-h-11 items-center gap-2 self-end text-sm">
            <input type="checkbox" name="marcadas" value="1" defaultChecked={marcadas === "1"} className="h-4 w-4" /> Solo marcadas
          </label>
          <div className="flex items-center gap-4 self-end">
            <button type="submit" className="min-h-11 rounded-xl bg-[#0061ff] px-5 text-sm font-semibold text-white hover:bg-[#0050d4]">Filtrar</button>
            {Object.values(filtro).some(Boolean) && <Link href={enlace({ ensayos })} className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">Quitar filtros</Link>}
          </div>
        </form>
        <div className="mt-5">
          {lectura.error ? <Aviso error texto={ERROR} /> : (
            <>
              {!lectura.completo && <Aviso error texto="No se leyeron todas: faltan las conversaciones más antiguas." />}
              <p role="status" className="text-sm text-[#44608f]">{lista.length} de {todas.length} conversaciones</p>
              {visibles.length === 0
                ? <Aviso texto={todas.length === 0 ? "Todavía no hay conversaciones." : "Ninguna conversación coincide con estos filtros."} />
                : <ListaConversaciones lista={visibles} enlace={(sesion) => enlace({ ...base, pagina: p.pagina }, { sesion })} />}
              <Paginas pagina={pagina} hayMas={lista.length > pagina * POR_PAGINA} enlace={(n) => enlace(base, { pagina: String(n) })} />
            </>
          )}
        </div>
      </Tarjeta>
    </>
  );
}

async function VistaHilo({ p, sesion }: { p: Parametros; sesion: string }) {
  const lectura = UUID.test(sesion) ? await leerHiloEquipo(sesion) : null;
  const conversacion = armarConversaciones(lectura?.filas ?? []).at(0);
  return (
    <>
      <Link href={enlace(p, { sesion: undefined })} className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">← Volver a las conversaciones</Link>
      <h2 className="text-lg font-bold">{conversacion ? nombreAlumno(conversacion) : "Conversación"}</h2>
      {lectura?.error ? <Aviso error texto={ERROR} />
        : conversacion ? <Hilo conversacion={conversacion} /> : <Aviso texto="Esta conversación no existe o no tiene mensajes." />}
    </>
  );
}

async function VistaEncuesta() {
  const filas = await leerEncuesta();
  if (!filas) return <Aviso error texto={ERROR} />;
  if (filas.length === 0) return <Aviso texto="Todavía no hay una encuesta cargada." />;
  return filas.map((fila) => <Encuesta key={fila.momento} fila={fila} />);
}

async function VistaPractica({ p }: { p: Parametros }) {
  const ensayos = p.ensayos === "1";
  const base: Parametros = { pestana: "practica", ensayos: p.ensayos, pagina: p.pagina, quiz: p.quiz };
  const [pagina, paginaQuiz] = [numero(p.pagina), numero(p.quiz)];
  const [practica, quiz, entregas] = await Promise.all([leerPractica(ensayos, pagina), leerQuizEquipo(ensayos, paginaQuiz), leerEntregas(ensayos)]);
  return (
    <>
      <Quienes base={{ pestana: "practica" }} ensayos={ensayos} />
      <Tarjeta titulo="Práctica paso a paso, por ejercicio" ayuda="La ayuda 4 muestra la solución. «Se detuvieron aquí» cuenta las prácticas sin terminar, según el último paso guardado.">
        {!practica ? <Aviso error texto={ERROR} /> : practica.filas.length === 0 ? <Aviso texto="No hay prácticas." /> : <Ejercicios filas={practica.filas} />}
        <Paginas pagina={pagina} hayMas={practica?.hayMas ?? false} enlace={(n) => enlace(base, { pagina: String(n) })} />
      </Tarjeta>
      <Tarjeta titulo="Quiz, por pregunta" ayuda="Solo quizzes entregados. El acierto son los puntos obtenidos sobre los posibles en lo que se respondió.">
        {!quiz ? <Aviso error texto={ERROR} /> : quiz.filas.length === 0 ? <Aviso texto="No hay quizzes entregados." /> : <Preguntas filas={quiz.filas} />}
        <Paginas pagina={paginaQuiz} hayMas={quiz?.hayMas ?? false} enlace={(n) => enlace(base, { quiz: String(n) })} />
      </Tarjeta>
      <Tarjeta titulo="Quién entregó la prueba" ayuda="Sin puntajes: la corrección se hace aparte.">
        {!entregas ? <Aviso error texto={ERROR} /> : entregas.length === 0 ? <Aviso texto="Nadie la ha entregado." /> : <Entregas filas={entregas} />}
      </Tarjeta>
    </>
  );
}

async function VistaCorregir({ p }: { p: Parametros }) {
  const pagina = numero(p.pagina);
  const marcadas = await leerMarcadas(pagina);
  return (
    <Tarjeta titulo="Por corregir" ayuda="Respuestas del tutor que marcó el equipo. Primero lo que falta resolver.">
      {!marcadas ? <Aviso error texto={ERROR} />
        : marcadas.filas.length === 0 ? <Aviso texto="No hay nada marcado." />
          : <PorCorregir filas={marcadas.filas} enlace={(sesion) => enlace({ sesion })} />}
      <Paginas pagina={pagina} hayMas={marcadas?.hayMas ?? false} enlace={(n) => enlace({ pestana: "corregir" }, { pagina: String(n) })} />
    </Tarjeta>
  );
}
