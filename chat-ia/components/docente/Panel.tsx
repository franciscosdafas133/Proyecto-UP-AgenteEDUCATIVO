import Link from "next/link";
import type { Panel as Datos } from "@/lib/panel";
import { paginasDeTema, SIN_TEMA } from "@/lib/temas";

const AZUL = "#0061ff";
const AMBAR = "#b45309";
const BAJO = 0.6;

const dia = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "UTC" });
const fechaHora = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });

function pct(valor: number | null) {
  return valor === null ? "—" : `${Math.round(valor * 100)} %`;
}

function enlaceSesion(sesionId: string) {
  return `/docente?vista=conversaciones&sesion=${sesionId}`;
}

function Seccion({ id, titulo, ayuda, children }: { id: string; titulo: string; ayuda: string; children: React.ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6 rounded-3xl border border-[#d4e1f7] bg-white p-6">
      <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
        {titulo}
      </h2>
      <p className="mt-1 text-sm leading-6 text-[#44608f]">{ayuda}</p>
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Vacio({ texto }: { texto: string }) {
  return <p className="rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">{texto}</p>;
}

function Tile({ valor, etiqueta, detalle }: { valor: string; etiqueta: string; detalle?: string }) {
  return (
    <div className="rounded-3xl border border-[#d4e1f7] bg-white px-5 py-4">
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#44608f]">{etiqueta}</p>
      <p className="mt-1 text-3xl font-bold tabular-nums">{valor}</p>
      {detalle && <p className="mt-1 text-xs text-[#44608f]">{detalle}</p>}
    </div>
  );
}

function Acierto({ tasa, respuestas }: { tasa: number | null; respuestas: number }) {
  if (tasa === null) return <span className="text-[#44608f]">Sin prácticas</span>;
  const bajo = tasa < BAJO;
  return (
    <span className="inline-flex items-center gap-1.5 tabular-nums" title={`${respuestas} respuestas en prácticas`}>
      {bajo && (
        <span aria-hidden className="inline-flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-bold text-white" style={{ background: AMBAR }}>
          !
        </span>
      )}
      <span className={bajo ? "font-semibold" : ""}>{pct(tasa)}</span>
      <span className="text-xs text-[#44608f]">de {respuestas}</span>
      {bajo && <span className="sr-only">acierto bajo</span>}
    </span>
  );
}

export function Panel({ datos }: { datos: Datos }) {
  const { resumen, temas, frecuentes, vacios, semanas, franjas, alumnos, acciones } = datos;
  const maxPreguntas = Math.max(1, ...temas.map((t) => t.preguntas));
  const maxSemana = Math.max(1, ...semanas.map((s) => s.preguntas));
  const totalFranjas = franjas.reduce((s, f) => s + f.preguntas, 0);
  const conErrores = temas.filter((t) => t.fallos.length > 0).sort((a, b) => b.fallos.length - a.fallos.length);
  const conPracticas = temas.some((t) => t.respuestas > 0);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-8 py-8">
      <section id="acciones" className="rounded-3xl bg-[#0e1f45] p-6 text-white">
        <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#67e7ff]" style={{ fontFamily: "var(--font-display)" }}>
          Para la próxima clase
        </h2>
        {acciones.length > 0 ? (
          <ul className="mt-4 space-y-3">
            {acciones.map((accion) => (
              <li key={accion.ancla} className="flex items-start justify-between gap-4 rounded-2xl bg-white/5 px-4 py-3">
                <span className="text-[15px] leading-6">{accion.texto}</span>
                <a href={`#${accion.ancla}`} className="shrink-0 text-sm font-semibold text-[#67e7ff] hover:underline">
                  Ver detalle
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm leading-6 text-white/80">
            Todavía no hay datos suficientes para sugerir acciones. Aparecen cuando los alumnos hacen preguntas y prácticas.
          </p>
        )}
      </section>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Tile valor={String(resumen.alumnos)} etiqueta="Alumnos" detalle={`${resumen.alumnosSemana} activos en los últimos 7 días`} />
        <Tile
          valor={String(resumen.preguntas)}
          etiqueta="Preguntas"
          detalle={`${resumen.preguntasSemana} en los últimos 7 días · ${resumen.conversaciones} ${resumen.conversaciones === 1 ? "conversación" : "conversaciones"}`}
        />
        <Tile valor={pct(resumen.tasa)} etiqueta="Acierto en prácticas" detalle={`${resumen.aciertos} de ${resumen.respuestas} respuestas`} />
        <Tile valor={String(resumen.sinSoporte)} etiqueta="Sin respaldo en el manual" detalle="Preguntas que Pluma no pudo responder" />
      </div>

      <Seccion
        id="temas"
        titulo="Temas: qué preguntan y cuánto aciertan"
        ayuda="El tema sale de las páginas del manual que Pluma usó para responder. El acierto sale de las prácticas de opción múltiple."
      >
        {temas.length === 0 ? (
          <Vacio texto="Sin preguntas todavía." />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-[0.12em] text-[#44608f]">
                <th className="pb-2 font-semibold">Tema</th>
                <th className="w-[38%] pb-2 font-semibold">Preguntas</th>
                <th className="pb-2 text-right font-semibold">Alumnos</th>
                <th className="pb-2 pl-6 font-semibold">Acierto</th>
                <th className="pb-2" />
              </tr>
            </thead>
            <tbody>
              {temas.map((fila) => (
                <tr key={fila.tema.id} className="border-t border-[#eef3fc]">
                  <td className="py-2.5 pr-4">
                    <span className="font-semibold">{fila.tema.nombre}</span>
                    <span className="block text-xs text-[#44608f]">
                      {fila.tema.id === SIN_TEMA.id
                        ? fila.pedidos.length > 0 ? `Prácticas pedidas: ${fila.pedidos.slice(0, 3).join(", ")}` : "Saludos, dudas generales o fuera del curso"
                        : `${fila.tema.bloque} · ${paginasDeTema(fila.tema)}`}
                    </span>
                  </td>
                  <td className="py-2.5">
                    <div className="flex items-center gap-2" title={`${fila.preguntas} preguntas sobre ${fila.tema.nombre}`}>
                      <div className="h-3 flex-1">
                        <div
                          className="h-3 rounded-r-[4px]"
                          style={{ width: `${(fila.preguntas / maxPreguntas) * 100}%`, minWidth: fila.preguntas ? 4 : 0, background: AZUL }}
                        />
                      </div>
                      <span className="w-8 text-right tabular-nums">{fila.preguntas}</span>
                    </div>
                  </td>
                  <td className="py-2.5 text-right tabular-nums">{fila.alumnos}</td>
                  <td className="py-2.5 pl-6"><Acierto tasa={fila.tasa} respuestas={fila.respuestas} /></td>
                  <td className="py-2.5 pl-4 text-right">
                    {fila.preguntas > 0 && (
                      <Link href={`/docente?vista=conversaciones&tema=${fila.tema.id}`} className="text-xs font-semibold text-[#0061ff] hover:underline">
                        Conversaciones
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Seccion>

      <Seccion
        id="errores"
        titulo="Errores frecuentes en las prácticas"
        ayuda="Preguntas que los alumnos fallaron, con la opción que eligieron y la correcta. Útiles como ejemplos para la clase."
      >
        {conErrores.length === 0 ? (
          <Vacio texto={conPracticas ? "Sin errores con detalle todavía. Las prácticas anteriores a esta versión solo guardaron el puntaje." : "Ningún alumno ha hecho prácticas todavía."} />
        ) : (
          <div className="space-y-6">
            {conErrores.slice(0, 4).map((fila) => (
              <div key={fila.tema.id}>
                <p className="font-semibold">
                  {fila.tema.nombre} <span className="font-normal text-[#44608f]">· {fila.fallos.length} {fila.fallos.length === 1 ? "error" : "errores"}, acierto {pct(fila.tasa)}</span>
                </p>
                <ul className="mt-3 grid gap-3 md:grid-cols-2">
                  {fila.fallos.slice(0, 4).map((fallo, i) => (
                    <li key={`${fallo.sesionId}-${i}`} className="rounded-2xl border border-[#d4e1f7] p-4 text-sm leading-6">
                      <p>{fallo.enunciado}</p>
                      <p className="mt-2">
                        <span className="text-[#44608f]">Eligió:</span> <span className="font-semibold">{fallo.elegida}</span>
                      </p>
                      <p>
                        <span className="text-[#44608f]">Correcta:</span> {fallo.correcta}
                      </p>
                      {fallo.porQue && <p className="mt-1 text-xs text-[#44608f]">{fallo.porQue}</p>}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Seccion>

      <div className="grid gap-6 lg:grid-cols-2">
        <Seccion
          id="frecuentes"
          titulo="Preguntas frecuentes"
          ayuda="Preguntas parecidas agrupadas por palabras en común, ordenadas por cuántos alumnos las hicieron."
        >
          {frecuentes.length === 0 ? (
            <Vacio texto="Sin preguntas todavía." />
          ) : (
            <ol className="space-y-3">
              {frecuentes.slice(0, 10).map((grupo, i) => (
                <li key={`${grupo.sesionId}-${i}`} className="flex gap-3 text-sm leading-6">
                  <span className="w-5 shrink-0 text-right tabular-nums text-[#44608f]">{i + 1}.</span>
                  <div className="min-w-0">
                    <Link href={enlaceSesion(grupo.sesionId)} className="hover:text-[#0061ff] hover:underline">{grupo.texto}</Link>
                    <p className="text-xs text-[#44608f]">
                      {grupo.tema.nombre} · {grupo.alumnos} {grupo.alumnos === 1 ? "alumno" : "alumnos"}
                      {grupo.veces > grupo.alumnos ? ` · ${grupo.veces} veces` : ""}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </Seccion>

        <Seccion
          id="vacios"
          titulo="Vacíos del material"
          ayuda="Preguntas que el manual no cubre. Pueden pedir material nuevo o estar fuera del curso."
        >
          {vacios.length === 0 ? (
            <Vacio texto="Ninguna pregunta quedó sin respaldo." />
          ) : (
            <ul className="space-y-3">
              {vacios.slice(0, 10).map((consulta, i) => (
                <li key={`${consulta.sesionId}-${i}`} className="text-sm leading-6">
                  <Link href={enlaceSesion(consulta.sesionId)} className="hover:text-[#0061ff] hover:underline">
                    {consulta.texto.length > 200 ? `${consulta.texto.slice(0, 199)}…` : consulta.texto}
                  </Link>
                  <p className="text-xs text-[#44608f]">{fechaHora.format(new Date(consulta.creado))}</p>
                </li>
              ))}
            </ul>
          )}
        </Seccion>
      </div>

      <Seccion id="uso" titulo="Cuándo usan Pluma" ayuda="Preguntas por semana (últimas 8) y por franja horaria, hora de Lima.">
        <div className="grid gap-8 lg:grid-cols-[2fr_1fr]">
          <div>
            <div className="flex h-40 items-end gap-2 border-b border-[#d4e1f7]">
              {semanas.map((semana) => (
                <div
                  key={semana.inicio}
                  className="group relative flex h-full flex-1 flex-col justify-end"
                  title={`Semana del ${dia.format(new Date(`${semana.inicio}T00:00:00Z`))}: ${semana.preguntas} preguntas de ${semana.alumnos} alumnos`}
                >
                  {semana.preguntas > 0 && <span className="mb-1 text-center text-xs tabular-nums text-[#44608f]">{semana.preguntas}</span>}
                  <div
                    className="rounded-t-[4px] group-hover:opacity-80"
                    style={{ height: `${(semana.preguntas / maxSemana) * 100}%`, minHeight: semana.preguntas ? 4 : 0, background: AZUL }}
                  />
                </div>
              ))}
            </div>
            <div className="mt-2 flex gap-2">
              {semanas.map((semana) => (
                <span key={semana.inicio} className="flex-1 text-center text-[11px] text-[#44608f]">
                  {dia.format(new Date(`${semana.inicio}T00:00:00Z`))}
                </span>
              ))}
            </div>
          </div>
          <ul className="space-y-3">
            {franjas.map((franja) => {
              const parte = totalFranjas ? franja.preguntas / totalFranjas : 0;
              return (
                <li key={franja.nombre} className="text-sm" title={`${franja.preguntas} preguntas`}>
                  <div className="flex justify-between">
                    <span>{franja.nombre}</span>
                    <span className="tabular-nums text-[#44608f]">{pct(totalFranjas ? parte : null)}</span>
                  </div>
                  <div className="mt-1 h-2 rounded-full bg-[#eef3fc]">
                    <div className="h-2 rounded-full" style={{ width: `${parte * 100}%`, background: AZUL }} />
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </Seccion>

      <Seccion
        id="alumnos"
        titulo="Alumnos"
        ayuda="Primero quienes aciertan menos en las prácticas. Un tema difícil es uno con menos de la mitad de aciertos."
      >
        {alumnos.length === 0 ? (
          <Vacio texto="Sin alumnos todavía." />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-[0.12em] text-[#44608f]">
                <th className="pb-2 font-semibold">Alumno</th>
                <th className="pb-2 text-right font-semibold">Preguntas</th>
                <th className="pb-2 pl-6 font-semibold">Acierto</th>
                <th className="pb-2 font-semibold">Temas difíciles</th>
                <th className="pb-2 font-semibold">Último uso</th>
              </tr>
            </thead>
            <tbody>
              {alumnos.map((fila) => (
                <tr key={fila.alumno} className="border-t border-[#eef3fc]">
                  <td className="py-2.5 pr-4">
                    <Link href={enlaceSesion(fila.sesionReciente)} className="font-semibold hover:text-[#0061ff] hover:underline">{fila.alumno}</Link>
                  </td>
                  <td className="py-2.5 text-right tabular-nums">{fila.preguntas}</td>
                  <td className="py-2.5 pl-6"><Acierto tasa={fila.tasa} respuestas={fila.respuestas} /></td>
                  <td className="py-2.5 pr-4 text-[#44608f]">{fila.temasDificiles.map((t) => t.nombre).join(", ") || "—"}</td>
                  <td className="py-2.5 text-[#44608f]">{fechaHora.format(new Date(fila.ultimo))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Seccion>
    </div>
  );
}
