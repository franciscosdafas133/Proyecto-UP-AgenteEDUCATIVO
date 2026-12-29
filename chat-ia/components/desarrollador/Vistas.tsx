import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Marcar } from "@/components/desarrollador/Marcar";
import { Revisar } from "@/components/desarrollador/Revisar";
import {
  conteo, nombreAlumno, nombreFormato, nombrePaso, respuestasEncuesta, totalesEncuesta, usoPorSemana, versionCorta,
  type Conversacion, type DetalleAlumno, type FilaEjercicio, type FilaEncuesta, type FilaPregunta, type Inicio, type Marcada, type Nombres, type TurnoEquipo,
} from "@/lib/desarrollador";
import { hoy } from "@/lib/calendario";
import { paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { NOMBRE_POLITICA } from "@/lib/panel";
import type { Json } from "@/lib/supabase/database.types";
import { temaPorId } from "@/lib/temas";

// Lo que pinta cada parte del centro de control. Se dibuja en el servidor; solo Marcar y Revisar corren en el navegador.

export const ERROR = "No se pudieron leer estos datos. No significa que no haya: falló la lectura. Recarga la página.";

const EN_LIMA = { timeZone: "America/Lima", hour: "numeric", minute: "2-digit" } as const;
const soloHora = new Intl.DateTimeFormat("es-PE", EN_LIMA);
const sinAnio = new Intl.DateTimeFormat("es-PE", { ...EN_LIMA, day: "numeric", month: "short" });
const conAnio = new Intl.DateTimeFormat("es-PE", { ...EN_LIMA, day: "numeric", month: "short", year: "numeric" });

/** «Hoy, 7:44 p. m.»; otro día, la fecha, con el año solo si no es el actual. */
export function cuando(valor: string, ahora = new Date()): string {
  const fecha = new Date(valor);
  const [dia, actual] = [hoy(fecha), hoy(ahora)];
  const texto = dia === actual ? `Hoy, ${soloHora.format(fecha)}` : (dia.slice(0, 4) === actual.slice(0, 4) ? sinAnio : conAnio).format(fecha);
  return texto.replace(/\s(?=[ap]\.)/, "\u00a0"); // La hora no se separa de «p. m.».
}
// Con espacio duro: el número no se separa de su palabra al cambiar de línea.
export const cuantos = (n: number, uno: string, varios: string) => `${n}\u00a0${n === 1 ? uno : varios}`;
const pct = (parte: number, total: number) => (total ? `${Math.round((parte / total) * 100)} %` : "—");
const nombreTema = (id: string) => temaPorId(id)?.nombre ?? id;

const enlaceTexto = "inline-flex min-h-11 items-center font-semibold text-[#0061ff] hover:underline";

export function Pagina({ children }: { children: React.ReactNode }) {
  return <main className="mx-auto max-w-5xl space-y-5 px-4 py-5 sm:px-8 sm:py-6">{children}</main>;
}

export function Pastillas({ nombre, opciones }: { nombre: string; opciones: { texto: string; href: string; activa: boolean }[] }) {
  return (
    <nav aria-label={nombre} className="flex flex-wrap gap-2 text-sm">
      {opciones.map(({ texto, href, activa }) => (
        <Link key={href} href={href} aria-current={activa ? "true" : undefined}
          className={`inline-flex min-h-11 items-center rounded-full px-4 font-semibold ${activa ? "bg-[#0e1f45] text-white" : "border border-[#d4e1f7] bg-white hover:border-[#0061ff]"}`}>
          {texto}
        </Link>
      ))}
    </nav>
  );
}

/** Los ensayos y las cuentas de prueba se miran aparte: nunca se suman a los de los alumnos. */
export function Quienes({ ensayos, alumnos, pruebas }: { ensayos: boolean; alumnos: string; pruebas: string }) {
  return (
    <nav aria-label="Cuentas" className="flex text-xs font-semibold">
      {[{ texto: "Reales", href: alumnos, activa: !ensayos }, { texto: "Ensayos", href: pruebas, activa: ensayos }].map(({ texto, href, activa }) => (
        // Se ve pequeña, pero se toca en 44 px.
        <Link key={href} href={href} aria-current={activa ? "true" : undefined} className="group inline-flex min-h-11 items-center">
          <span className={`border border-[#d4e1f7] px-3 py-1 group-first:rounded-l-lg group-last:-ml-px group-last:rounded-r-lg ${activa ? "bg-[#d4e1f7]" : "bg-white text-[#44608f] group-hover:text-[#0061ff]"}`}>{texto}</span>
        </Link>
      ))}
    </nav>
  );
}

export function Tarjeta({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-[#d4e1f7] bg-white p-4 sm:p-6">
      <h2 className="text-lg font-bold">{titulo}</h2>
      {ayuda && <p className="mt-1.5 text-sm leading-6 text-[#44608f]">{ayuda}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function Aviso({ texto, error = false }: { texto: string; error?: boolean }) {
  return (
    <p role={error ? "alert" : undefined} className={`rounded-2xl px-4 py-6 text-center text-sm ${error ? "bg-[#fff7ed] text-[#9a3412]" : "bg-[#f5f8ff] text-[#44608f]"}`}>
      {texto}
    </p>
  );
}

function Etiqueta({ children, alerta = false }: { children: React.ReactNode; alerta?: boolean }) {
  return <span className={`inline-block max-w-full break-words rounded-full px-2.5 py-0.5 text-xs font-semibold ${alerta ? "bg-[#fff1d6] text-[#8a5a00]" : "bg-[#eef3fc] text-[#00286b]"}`}>{children}</span>;
}

export function Cifras({ cifras }: { cifras: { texto: string; total: number | null; href: string }[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {cifras.map(({ texto, total, href }) => (
        <li key={href}>
          <Link href={href} className="block h-full rounded-2xl border border-[#d4e1f7] bg-[#f5f8ff] px-4 py-3 hover:border-[#0061ff]">
            <span className="block text-2xl font-bold tabular-nums">{total ?? "—"}</span>
            <span className="block text-sm leading-5 text-[#44608f]">{texto}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function Ultimos({ filas, nombres }: { filas: Inicio["ultimos"]; nombres: Nombres }) {
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {filas.map((fila) => (
        <li key={fila.turno_id} className="py-2 first:pt-0 last:pb-0">
          <Link href={`/desarrollador?sesion=${fila.sesion_id}#t-${fila.turno_id}`} className="-mx-2 block rounded-xl px-2 py-2 hover:bg-[#f5f8ff]">
            <span className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="min-w-0 break-words font-semibold">{nombreAlumno(fila, nombres)}</span>
              <span className="text-xs text-[#44608f]">{cuando(fila.creado)}</span>
            </span>
            <span className="mt-1 line-clamp-2 break-words text-sm leading-6">{fila.texto || "Sin texto"}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ListaConversaciones({ lista, nombres, enlace }: { lista: Conversacion[]; nombres: Nombres; enlace: (conversacion: Conversacion) => string }) {
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {lista.map((conversacion) => {
        const { casos } = conversacion;
        const primera = casos.find((caso) => caso.pregunta?.texto)?.pregunta?.texto ?? "";
        const temas = [...new Set(casos.flatMap(({ consulta }) => consulta?.tema.nombre ?? []))];
        const respuestas = casos.flatMap((caso) => caso.respuestas);
        return (
          <li key={conversacion.sesionId} className="py-2 first:pt-0 last:pb-0">
            <Link href={enlace(conversacion)} className="-mx-2 block rounded-xl px-2 py-2 hover:bg-[#f5f8ff]">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="min-w-0 break-words font-semibold">{nombreAlumno(conversacion, nombres)}</span>
                <span className="text-xs text-[#44608f]">{cuando(conversacion.ultimo)} · {cuantos(casos.length, "mensaje", "mensajes")}</span>
              </span>
              <span className="mt-1 line-clamp-2 break-words text-sm leading-6">{primera || "Sin texto"}</span>
              <span className="mt-2 flex flex-wrap gap-1.5">
                {temas.slice(0, 3).map((tema) => <Etiqueta key={tema}>{tema}</Etiqueta>)}
                {casos.some(({ pregunta }) => pregunta?.valoracion === -1) && <Etiqueta alerta>Pulgar abajo</Etiqueta>}
                {casos.some(({ pregunta }) => pregunta?.tipo_error && pregunta.validado === null) && <Etiqueta alerta>Error por revisar</Etiqueta>}
                {respuestas.some(({ sin_respaldo }) => sin_respaldo) && <Etiqueta alerta>Sin respaldo</Etiqueta>}
                {respuestas.some(({ causa, resuelta }) => causa && !resuelta) && <Etiqueta alerta>Por corregir</Etiqueta>}
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Texto({ children }: { children: string | null }) {
  return <ReactMarkdown remarkPlugins={[remarkGfm]}>{children || "…"}</ReactMarkdown>;
}

function Burbuja({ turno }: { turno: TurnoEquipo }) {
  const deAlumno = turno.rol === "user";
  const texto = deAlumno || !turno.texto ? turno.texto : paginasImpresasEnTexto(turno.texto);
  return (
    <div className={`rounded-3xl px-4 py-4 sm:px-5 ${deAlumno ? "border border-[#d4e1f7] bg-white" : "bg-[#0e1f45] text-white"}`}>
      <p className={`text-[11px] font-semibold uppercase tracking-[0.14em] ${deAlumno ? "text-[#0061ff]" : "text-[#67e7ff]"}`} style={{ fontFamily: "var(--font-display)" }}>
        {deAlumno ? "Estudiante" : "EDÜKA"}
      </p>
      <div className="prose-chat mt-2 overflow-x-auto text-[15px] leading-7">
        <Texto>{texto}</Texto>
      </div>
    </div>
  );
}

export function Hilo({ conversacion }: { conversacion: Conversacion }) {
  return (
    <ol className="space-y-6">
      {conversacion.casos.map(({ pregunta, consulta, respuestas }, i) => (
        <li key={pregunta?.turno_id ?? i} className="space-y-3">
          {pregunta && (
            <div id={`t-${pregunta.turno_id}`} className="max-w-[40rem] scroll-mt-6 space-y-2">
              <Burbuja turno={pregunta} />
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#44608f]">
                {cuando(pregunta.creado)}
                {consulta && <Etiqueta>{consulta.tema.nombre}</Etiqueta>}
                {pregunta.valoracion !== null && <Etiqueta alerta={pregunta.valoracion === -1}>{pregunta.valoracion === -1 ? "Pulgar abajo" : "Pulgar arriba"}</Etiqueta>}
                {respuestas.some(({ sin_respaldo }) => sin_respaldo) && <Etiqueta alerta>Sin respaldo en el manual</Etiqueta>}
                {consulta?.sinIntentar && <Etiqueta alerta>Pidió la solución sin intentar</Etiqueta>}
              </div>
              {pregunta.tipo_error && (
                <div className="rounded-2xl border border-[#d4e1f7] bg-white px-4 py-3 text-sm">
                  <p className="mb-2">
                    La IA detectó: <b>{pregunta.tipo_error}</b>{pregunta.detalle ? ` · ${pregunta.detalle}` : ""}
                  </p>
                  {/* La key con el estado reinicia el botón cuando el refresco trae el valor nuevo. */}
                  <Revisar key={String(pregunta.validado)} turnoId={pregunta.turno_id} validado={pregunta.validado} />
                </div>
              )}
            </div>
          )}
          {respuestas.map((respuesta) => (
            <div key={respuesta.turno_id} id={`t-${respuesta.turno_id}`} className="ml-auto max-w-[40rem] scroll-mt-6 space-y-2">
              <Burbuja turno={respuesta} />
              <p className="text-xs text-[#44608f]">
                {cuando(respuesta.creado)} · {versionCorta(respuesta.version)}
                {respuesta.politica ? ` · ${NOMBRE_POLITICA[respuesta.politica] ?? respuesta.politica}` : ""}
              </p>
              <Marcar turnoId={respuesta.turno_id} marca={respuesta.causa === null ? null
                : { causa: respuesta.causa, nota: respuesta.nota ?? "", resuelta: respuesta.resuelta === true }} />
            </div>
          ))}
        </li>
      ))}
    </ol>
  );
}

export function PorCorregir({ filas, nombres }: { filas: Marcada[]; nombres: Nombres }) {
  return (
    <ul className="space-y-4">
      {filas.map((fila) => (
        <li key={fila.turno_id} className="space-y-2 rounded-2xl bg-[#f5f8ff] p-4">
          <p className="flex flex-wrap items-center justify-between gap-x-3 text-xs text-[#44608f]">
            <span><b className="text-sm text-[#00286b]">{nombreAlumno(fila, nombres)}</b> · {cuando(fila.creado)} · {versionCorta(fila.version)}</span>
            <Link href={`/desarrollador?sesion=${fila.sesion_id}#t-${fila.turno_id}`} className={enlaceTexto}>Ver la conversación</Link>
          </p>
          <div className="line-clamp-3 text-sm"><div className="prose-chat"><Texto>{fila.texto ? paginasImpresasEnTexto(fila.texto) : fila.texto}</Texto></div></div>
          <Marcar conNota turnoId={fila.turno_id} marca={{ causa: fila.causa, nota: fila.nota, resuelta: fila.resuelta }} />
        </li>
      ))}
    </ul>
  );
}

const MOMENTO: Record<string, string> = { entrada: "Prueba de entrada", salida: "Prueba de salida" };

export function Encuestado({ preguntas, encuesta }: { preguntas: Json; encuesta: Json }) {
  return (
    <dl className="space-y-3 text-sm leading-6">
      {respuestasEncuesta(preguntas, encuesta).map(({ id, consigna, respuesta }) => (
        <div key={id}>
          <dt className="text-[#44608f]">{consigna}</dt>
          <dd className="break-words font-semibold">{respuesta}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Encuesta({ fila, nombres, ensayos }: { fila: FilaEncuesta; nombres: Nombres; ensayos: boolean }) {
  const respuestas = fila.respuestas as { alumno: number; encuesta: Json }[];
  return (
    <Tarjeta titulo={`Encuesta de la ${(MOMENTO[fila.momento] ?? fila.momento).toLowerCase()}`} ayuda={`${cuantos(fila.respondieron, "persona respondió", "personas respondieron")} la encuesta.`}>
      {fila.respondieron === 0 ? <Aviso texto="Nadie la ha entregado." /> : (
        <>
          <ol className="space-y-6">
            {totalesEncuesta(fila).map((pregunta) => (
              <li key={pregunta.id}>
                <p className="text-xs text-[#44608f]">{pregunta.parte}</p>
                <p className="font-semibold leading-6">{pregunta.consigna}</p>
                <ul className="mt-2 space-y-2 text-sm">
                  {pregunta.opciones.map((opcion) => (
                    <li key={opcion.id}>
                      <span className="flex justify-between gap-3">
                        <span className="min-w-0 break-words">{opcion.texto}</span>
                        <span className="shrink-0 tabular-nums text-[#44608f]">{opcion.total} · {pct(opcion.total, fila.respondieron)}</span>
                      </span>
                      <span aria-hidden className="mt-1 block h-2 rounded-full bg-[#eef3fc]">
                        <span className="block h-2 rounded-full bg-[#0061ff]" style={{ width: `${(opcion.total / fila.respondieron) * 100}%` }} />
                      </span>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
          <h3 className="mt-8 font-bold">Respuestas de cada {ensayos ? "ensayo" : "alumno"}</h3>
          <ul className="divide-y divide-[#eef3fc]">
            {respuestas.map(({ alumno, encuesta }) => (
              <li key={alumno}>
                <Desplegable titulo={nombreAlumno({ alumno, ensayo: ensayos }, nombres)}><Encuestado preguntas={fila.preguntas} encuesta={encuesta} /></Desplegable>
              </li>
            ))}
          </ul>
        </>
      )}
    </Tarjeta>
  );
}

function Desplegable({ titulo, dato, children }: { titulo: string; dato?: string; children: React.ReactNode }) {
  return (
    <details>
      <summary className="cursor-pointer break-words py-3 text-sm leading-6">
        <b>{titulo}</b>{dato && <span className="text-[#44608f]"> · {dato}</span>}
      </summary>
      <div className="pb-4">{children}</div>
    </details>
  );
}

export function PruebasAlumno({ pruebas }: { pruebas: DetalleAlumno["pruebas"] }) {
  if (pruebas.length === 0) return <Aviso texto="No la ha empezado." />;
  return pruebas.map((prueba) => (
    <div key={prueba.momento}>
      {/* La tarjeta ya se llama «Prueba de entrada»: solo se nombra la otra. */}
      {prueba.momento !== "entrada" && <h3 className="mt-4 text-sm font-bold">{MOMENTO[prueba.momento] ?? prueba.momento}</h3>}
      <Datos pares={[
        ["Entregada", prueba.entregado ? cuando(prueba.entregado) : "todavía no"],
        ["Empezó", cuando(prueba.empezado)],
        ["Encuesta", prueba.encuesta_entregada ? "entregada" : "sin entregar"],
      ]} />
    </div>
  ));
}

export function Uso({ semanas }: { semanas: ReturnType<typeof usoPorSemana> }) {
  if (semanas.length === 0) return <Aviso texto="Todavía no hay uso." />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm tabular-nums">
        <thead className="text-xs text-[#44608f]">
          <tr>{["Semana", "Mensajes", "Prácticas", "Quizzes"].map((titulo) => <th key={titulo} scope="col" className="py-2 pr-2 font-semibold">{titulo}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-[#eef3fc]">
          {semanas.map((fila) => (
            <tr key={fila.nombre}>
              <th scope="row" className="py-2 pr-2 font-semibold">{fila.nombre}</th>
              <td>{fila.mensajes}</td><td>{fila.practicas}</td><td>{fila.quizzes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResumenConversaciones({ filas }: { filas: DetalleAlumno["conversaciones"] }) {
  if (filas.length === 0) return <Aviso texto="No ha escrito." />;
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {filas.map((fila) => (
        <li key={fila.sesion_id} className="py-2 first:pt-0 last:pb-0">
          <Link href={`/desarrollador?sesion=${fila.sesion_id}#t-${fila.ultimo_turno}`} className="-mx-2 block rounded-xl px-2 py-2 hover:bg-[#f5f8ff]">
            <span className="line-clamp-2 break-words text-sm leading-6">{fila.primera || "Sin texto"}</span>
            <span className="text-xs text-[#44608f]">{cuando(fila.ultimo)} · {cuantos(fila.mensajes, "mensaje", "mensajes")}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ErroresAlumno({ filas }: { filas: DetalleAlumno["errores"] }) {
  if (filas.length === 0) return <Aviso texto="No hay errores." />;
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {filas.map((fila) => (
        <li key={fila.turno_id} className="py-3 text-sm leading-6 first:pt-0 last:pb-0">
          <p className="break-words"><b>{fila.tipo_error}</b>{fila.detalle ? ` · ${fila.detalle}` : ""}</p>
          {fila.texto && <p className="line-clamp-2 break-words text-[#44608f]">«{fila.texto}»</p>}
          <p className="flex flex-wrap items-center gap-x-3 text-xs text-[#44608f]">
            {cuando(fila.creado)}
            <Etiqueta alerta={fila.validado === null}>{fila.validado === null ? "Por revisar" : fila.validado ? "Confirmado" : "Descartado"}</Etiqueta>
            <Link href={`/desarrollador?sesion=${fila.sesion_id}#t-${fila.turno_id}`} className={enlaceTexto}>Ver la conversación</Link>
          </p>
        </li>
      ))}
    </ul>
  );
}

const estado = (terminado: boolean, actualizado: string) => `${terminado ? "terminado" : "sin terminar"} · ${cuando(actualizado)}`;

export function PracticasAlumno({ filas }: { filas: DetalleAlumno["practicas"] }) {
  if (filas.length === 0) return <Aviso texto="No ha practicado." />;
  return (
    <ul className="-my-2 divide-y divide-[#eef3fc]">
      {filas.map((fila) => (
        <li key={fila.id}>
          <Desplegable titulo={nombreTema(fila.tema)} dato={estado(fila.terminado, fila.actualizado)}>
            {fila.eventos.length === 0 ? <Aviso texto="No guardó ningún paso." /> : (
              <ol className="space-y-3 text-sm leading-6">
                {fila.eventos.map((evento) => (
                  <li key={evento.id}>
                    <p className="text-xs text-[#44608f]">
                      {[evento.fase === "cierre" ? "Cierre" : `Ejercicio ${evento.caso + 1}`, evento.accion, `ayuda ${evento.nivel}`, evento.resultado].filter(Boolean).join(" · ").replaceAll("_", " ")}
                    </p>
                    {evento.texto && <p className="break-words">«{evento.texto}»</p>}
                  </li>
                ))}
              </ol>
            )}
          </Desplegable>
        </li>
      ))}
    </ul>
  );
}

export function QuizzesAlumno({ filas }: { filas: DetalleAlumno["quizzes"] }) {
  if (filas.length === 0) return <Aviso texto="No ha hecho quizzes." />;
  return (
    <ul className="-my-2 divide-y divide-[#eef3fc]">
      {filas.map((fila) => (
        <li key={fila.id}>
          <Desplegable titulo={fila.titulo} dato={estado(fila.terminado, fila.actualizado)}>
            <ol className="space-y-4 text-sm leading-6">
              {fila.preguntas.map((pregunta, i) => (
                <li key={pregunta.id}>
                  <p className="break-words"><b>{i + 1}.</b> {pregunta.enunciado}</p>
                  {pregunta.texto && <p className="line-clamp-3 break-words text-[#44608f]">{pregunta.texto}</p>}
                  <p className="break-words"><b>Respondió:</b> {Object.values(pregunta.respuesta ?? {}).filter((valor) => valor.trim()).join(" · ") || "en blanco"}</p>
                  {pregunta.puntos !== null && (
                    <p className="text-xs text-[#44608f]">{pregunta.pendiente ? "Por corregir" : `${pregunta.puntos} de ${cuantos(pregunta.maximo ?? 0, "punto", "puntos")}`}</p>
                  )}
                </li>
              ))}
            </ol>
          </Desplegable>
        </li>
      ))}
    </ul>
  );
}

function Datos({ pares }: { pares: [string, string][] }) {
  return (
    <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
      {pares.map(([nombre, valor]) => (
        <div key={nombre} className="flex gap-1.5">
          <dt className="text-[#44608f]">{nombre}</dt>
          <dd className="font-semibold tabular-nums">{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Ejercicios({ filas }: { filas: FilaEjercicio[] }) {
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {filas.map((fila) => {
        const detenidos = conteo(fila.detenidos);
        const ayudas = conteo(fila.ayudas).sort((a, b) => Number(a[0]) - Number(b[0]));
        return (
          <li key={`${fila.banco_id}-${fila.ejercicio}`} className="py-4 first:pt-0 last:pb-0">
            <p className="text-xs text-[#44608f]">{nombreTema(fila.tema)} · {fila.es_cierre ? "Cierre" : `Ejercicio ${fila.ejercicio + 1}`}</p>
            <p className="break-words text-sm leading-6">{fila.pregunta ?? "Sin enunciado"}</p>
            <Datos pares={[
              ["Empezaron", String(fila.empezaron)],
              ["Terminaron", `${fila.terminaron} (${pct(fila.terminaron, fila.empezaron)})`],
              ["Lo dejaron para repasar", String(fila.para_repasar)],
              ["Vieron la solución", String(fila.vieron_solucion)],
            ]} />
            <p className="mt-1 text-sm text-[#44608f]">
              Ayuda más alta que usaron: {ayudas.map(([nivel, n]) => `${nivel === "0" ? "ninguna" : `ayuda ${nivel}`} (${n})`).join(", ")}
            </p>
            {detenidos.length > 0 && (
              <p className="mt-1 text-sm text-[#8a5a00]">Se detuvieron aquí: {detenidos.map(([paso, n]) => `${nombrePaso(paso)} (${n})`).join("; ")}</p>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function Preguntas({ filas }: { filas: FilaPregunta[] }) {
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {filas.map((fila, i) => (
        <li key={`${fila.id}-${i}`} className="py-4 first:pt-0 last:pb-0">
          <p className="break-all text-xs text-[#44608f]">{nombreTema(fila.tema)} · {nombreFormato(fila.formato)} · {fila.id}</p>
          <p className="break-words text-sm leading-6">{fila.enunciado ?? "Sin enunciado"}</p>
          {fila.texto && <p className="line-clamp-3 break-words text-sm leading-6 text-[#44608f]">{fila.texto}</p>}
          <Datos pares={[["Intentos", String(fila.intentos)], ["Acierto", pct(fila.puntos, fila.maximo)], ["En blanco", String(fila.omitidos)]]} />
        </li>
      ))}
    </ul>
  );
}

export function Entregas({ filas, nombres }: { filas: { momento: string; alumno: number }[]; nombres: Nombres }) {
  return [...new Set(filas.map((fila) => fila.momento))].map((momento) => {
    const suyas = filas.filter((fila) => fila.momento === momento);
    return (
      <div key={momento} className="mb-4">
        <p className="text-sm font-semibold">{MOMENTO[momento] ?? momento}: {cuantos(suyas.length, "entrega", "entregas")}</p>
        <ul className="mt-2 flex flex-wrap gap-1.5">{suyas.map((fila) => <li key={fila.alumno}><Etiqueta>{nombreAlumno(fila, nombres)}</Etiqueta></li>)}</ul>
      </div>
    );
  });
}

export function Paginas({ pagina, hayMas, enlace }: { pagina: number; hayMas: boolean; enlace: (pagina: number) => string }) {
  if (pagina === 1 && !hayMas) return null;
  return (
    <nav aria-label="Páginas" className="mt-4 flex items-center justify-between gap-4 text-sm">
      {pagina > 1 ? <Link href={enlace(pagina - 1)} className={enlaceTexto}>← Anterior</Link> : <span />}
      <span className="text-[#44608f]">Página {pagina}</span>
      {hayMas ? <Link href={enlace(pagina + 1)} className={enlaceTexto}>Siguiente →</Link> : <span />}
    </nav>
  );
}
