import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Marcar } from "@/components/desarrollador/Marcar";
import { Revisar } from "@/components/desarrollador/Revisar";
import {
  conteo, nombreAlumno, nombreFormato, nombrePaso, nombreVersion, totalesEncuesta,
  type Conversacion, type FilaEjercicio, type FilaEncuesta, type FilaPregunta, type Marcada, type TurnoEquipo,
} from "@/lib/desarrollador";
import { NOMBRE_POLITICA } from "@/lib/panel";
import { temaPorId } from "@/lib/temas";

// Lo que pinta cada pestaña de la vista del desarrollador. Se dibuja en el servidor; solo Marcar y Revisar corren en el navegador.

const fecha = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });
const cuando = (valor: string) => fecha.format(new Date(valor));
const cuantos = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`;
const pct = (parte: number, total: number) => (total ? `${Math.round((parte / total) * 100)} %` : "—");
const nombreTema = (id: string) => temaPorId(id)?.nombre ?? id;

export function Tarjeta({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-[#d4e1f7] bg-white p-4 sm:p-6">
      <h2 className="text-lg font-bold">{titulo}</h2>
      {ayuda && <p className="mt-1.5 text-sm leading-6 text-[#44608f]">{ayuda}</p>}
      <div className="mt-5">{children}</div>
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
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${alerta ? "bg-[#fff1d6] text-[#8a5a00]" : "bg-[#eef3fc] text-[#00286b]"}`}>{children}</span>;
}

export function ListaConversaciones({ lista, enlace }: { lista: Conversacion[]; enlace: (sesion: string) => string }) {
  return (
    <ul className="divide-y divide-[#eef3fc]">
      {lista.map((conversacion) => {
        const { casos } = conversacion;
        const primera = casos.find((caso) => caso.pregunta?.texto)?.pregunta?.texto ?? "";
        const temas = [...new Set(casos.flatMap(({ consulta }) => consulta?.tema.nombre ?? []))];
        const respuestas = casos.flatMap((caso) => caso.respuestas);
        return (
          <li key={conversacion.sesionId} className="py-3">
            <Link href={enlace(conversacion.sesionId)} className="block rounded-xl px-2 py-1 hover:bg-[#f5f8ff]">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="font-semibold">{nombreAlumno(conversacion)}</span>
                <span className="text-xs text-[#44608f]">{cuando(conversacion.ultimo)} · {cuantos(casos.length, "mensaje", "mensajes")}</span>
              </span>
              <span className="mt-1 line-clamp-2 break-words text-sm leading-6">{primera || "Sin texto"}</span>
              <span className="mt-2 flex flex-wrap gap-1.5">
                {temas.slice(0, 3).map((tema) => <Etiqueta key={tema}>{tema}</Etiqueta>)}
                {casos.some(({ pregunta }) => pregunta?.valoracion === -1) && <Etiqueta alerta>Pulgar abajo</Etiqueta>}
                {casos.some(({ pregunta }) => pregunta?.tipo_error && pregunta.validado === null) && <Etiqueta alerta>Error por revisar</Etiqueta>}
                {respuestas.some(({ causa, resuelta }) => causa && !resuelta) && <Etiqueta alerta>Por corregir</Etiqueta>}
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Burbuja({ turno }: { turno: TurnoEquipo }) {
  const deAlumno = turno.rol === "user";
  return (
    <div className={`rounded-3xl px-4 py-4 sm:px-5 ${deAlumno ? "border border-[#d4e1f7] bg-white" : "bg-[#0e1f45] text-white"}`}>
      <p className={`text-[11px] font-semibold uppercase tracking-[0.14em] ${deAlumno ? "text-[#0061ff]" : "text-[#67e7ff]"}`} style={{ fontFamily: "var(--font-display)" }}>
        {deAlumno ? "Estudiante" : "EDÜKA"}
      </p>
      <div className="prose-chat mt-2 overflow-x-auto text-[15px] leading-7">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{turno.texto || "…"}</ReactMarkdown>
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
            <div className="max-w-[40rem] space-y-2">
              <Burbuja turno={pregunta} />
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#44608f]">
                {cuando(pregunta.creado)}
                {consulta && <Etiqueta>{consulta.tema.nombre}</Etiqueta>}
                {pregunta.valoracion !== null && <Etiqueta alerta={pregunta.valoracion === -1}>{pregunta.valoracion === -1 ? "Pulgar abajo" : "Pulgar arriba"}</Etiqueta>}
                {consulta?.sinSoporte && <Etiqueta alerta>Sin respaldo en el manual</Etiqueta>}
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
                {cuando(respuesta.creado)} · {nombreVersion(respuesta.version)}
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

export function PorCorregir({ filas, enlace }: { filas: Marcada[]; enlace: (sesion: string) => string }) {
  return (
    <ul className="space-y-4">
      {filas.map((fila) => (
        <li key={fila.turno_id} className="space-y-2 rounded-2xl bg-[#f5f8ff] p-4">
          <p className="flex flex-wrap items-center justify-between gap-x-3 text-xs text-[#44608f]">
            <span><b className="text-sm text-[#00286b]">{nombreAlumno(fila)}</b> · {cuando(fila.creado)} · {nombreVersion(fila.version)}</span>
            <Link href={`${enlace(fila.sesion_id)}#t-${fila.turno_id}`} className="inline-flex min-h-11 items-center font-semibold text-[#0061ff] hover:underline">Ver la conversación</Link>
          </p>
          <p className="line-clamp-3 break-words text-sm leading-6">{fila.texto}</p>
          {fila.nota && <p className="whitespace-pre-wrap break-words text-sm leading-6"><b>Nota:</b> {fila.nota}</p>}
          <Marcar turnoId={fila.turno_id} marca={{ causa: fila.causa, nota: fila.nota, resuelta: fila.resuelta }} />
        </li>
      ))}
    </ul>
  );
}

const MOMENTO: Record<string, string> = { entrada: "Prueba de entrada", salida: "Prueba de salida" };

export function Encuesta({ fila }: { fila: FilaEncuesta }) {
  return (
    <Tarjeta
      titulo={MOMENTO[fila.momento] ?? fila.momento}
      ayuda={`${cuantos(fila.respondieron, "alumno respondió", "alumnos respondieron")} la encuesta. Ensayos aparte: ${fila.ensayos}.`}
    >
      {!fila.totales ? <Aviso texto="Los totales aparecen cuando hayan respondido al menos 5 alumnos: con menos se podría saber qué contestó cada uno." /> : (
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
      )}
    </Tarjeta>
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
          <li key={`${fila.banco_id}-${fila.ejercicio}`} className="py-4">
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
        <li key={`${fila.id}-${i}`} className="py-4">
          <p className="break-all text-xs text-[#44608f]">{nombreTema(fila.tema)} · {nombreFormato(fila.formato)} · {fila.id}</p>
          <p className="break-words text-sm leading-6">{fila.enunciado ?? "Sin enunciado"}</p>
          {fila.texto && <p className="line-clamp-3 break-words text-sm leading-6 text-[#44608f]">{fila.texto}</p>}
          <Datos pares={[["Intentos", String(fila.intentos)], ["Acierto", pct(fila.puntos, fila.maximo)], ["En blanco", String(fila.omitidos)]]} />
        </li>
      ))}
    </ul>
  );
}

export function Entregas({ filas }: { filas: { momento: string; alumno: number }[] }) {
  return [...new Set(filas.map((fila) => fila.momento))].map((momento) => {
    const suyas = filas.filter((fila) => fila.momento === momento);
    return (
      <div key={momento} className="mb-4">
        <p className="text-sm font-semibold">{MOMENTO[momento] ?? momento}: {cuantos(suyas.length, "entrega", "entregas")}</p>
        <ul className="mt-2 flex flex-wrap gap-1.5">{suyas.map((fila) => <li key={fila.alumno}><Etiqueta>{nombreAlumno(fila)}</Etiqueta></li>)}</ul>
      </div>
    );
  });
}

export function Paginas({ pagina, hayMas, enlace }: { pagina: number; hayMas: boolean; enlace: (pagina: number) => string }) {
  if (pagina === 1 && !hayMas) return null;
  const clase = "inline-flex min-h-11 items-center font-semibold text-[#0061ff] hover:underline";
  return (
    <nav aria-label="Páginas" className="mt-4 flex items-center justify-between gap-4 text-sm">
      {pagina > 1 ? <Link href={enlace(pagina - 1)} className={clase}>← Anterior</Link> : <span />}
      <span className="text-[#44608f]">Página {pagina}</span>
      {hayMas ? <Link href={enlace(pagina + 1)} className={clase}>Siguiente →</Link> : <span />}
    </nav>
  );
}
