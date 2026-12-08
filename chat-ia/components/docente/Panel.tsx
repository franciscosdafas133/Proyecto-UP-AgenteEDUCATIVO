import Link from "next/link";
import { presentar, type Directorio } from "@/lib/alias";
import { Desplegable } from "@/components/docente/Desplegable";
import { ElegirMetrica } from "@/components/docente/ElegirMetrica";
import { EnlaceDetalle } from "@/components/docente/EnlaceDetalle";
import { Identidad } from "@/components/docente/Identidad";
import { Revisar as RevisarCliente } from "@/components/docente/Revisar";
import { historialRevisado, rotuloRevisionIA, type Consulta, type Panel as Datos, type PuntoTema } from "@/lib/panel";
import { paginasDeTema, SIN_TEMA } from "@/lib/temas";

const METRICAS = [
  { id: "temas", nombre: "Temas" },
  { id: "errores", nombre: "Errores en prácticas" },
  { id: "errores-ia", nombre: "Errores de lengua" },
  { id: "frecuentes", nombre: "Preguntas frecuentes" },
  { id: "vacios", nombre: "Vacíos del material" },
  { id: "ayuda", nombre: "Cómo piden ayuda" },
  { id: "valoraciones", nombre: "Valoración" },
  { id: "uso", nombre: "Tendencia" },
  { id: "alumnos", nombre: "Alumnos" },
  { id: "practica", nombre: "Práctica paso a paso" },
  { id: "metricas-quizzes", nombre: "Quizzes" },
  { id: "metricas-fotos", nombre: "Textos manuscritos" },
];

const AZUL = "#0061ff";
const AMBAR = "#b45309";
const BAJO = 0.6;
const COLORES_TEMA = ["#0061ff", "#67e7ff", "#b45309", "#7a1f34", "#c5d0e6"];

const dia = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "UTC" });
const fechaHora = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });

function pct(valor: number | null) {
  return valor === null ? "—" : `${Math.round(valor * 100)} %`;
}

function enlaceSesion(sesionId: string) {
  return `/docente?vista=conversaciones&sesion=${sesionId}`;
}

function Seccion({ id, titulo, ayuda, children }: { id: string; titulo: string; ayuda: string; children: React.ReactNode }) {
  return <Desplegable id={id} titulo={titulo} ayuda={ayuda}>{children}</Desplegable>;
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

function recorte(texto: string, largo = 200) {
  return texto.length > largo ? `${texto.slice(0, largo - 1)}…` : texto;
}

function Tendencia({
  semanas,
  maximo,
  tendencia,
  periodo,
}: {
  semanas: Datos["semanas"];
  maximo: number;
  tendencia: Datos["tendencia"];
  periodo: string;
}) {
  const serie = serieDeTemas(semanas);
  const suben = tendencia.filter((fila) => fila.delta > 0);
  const bajan = tendencia.filter((fila) => fila.delta < 0);
  return (
    <div>
      <div className="flex h-40 items-end gap-2 border-b border-[#d4e1f7]">
        {semanas.map((semana) => {
          const { partes, otros } = partesDeSemana(semana.porTema, serie);
          const tituloTemas = semana.porTema.map((punto) => `${punto.nombre}: ${punto.n}`).join(", ");
          return (
            <div
              key={semana.inicio}
              className="flex h-full flex-1 flex-col justify-end"
              title={`Semana del ${dia.format(new Date(`${semana.inicio}T00:00:00Z`))}: ${semana.preguntas} preguntas. ${tituloTemas}`}
            >
              {semana.preguntas > 0 && <span className="mb-1 text-center text-xs tabular-nums text-[#44608f]">{semana.preguntas}</span>}
              <div className="flex flex-col-reverse overflow-hidden rounded-t-[4px]" style={{ height: `${(semana.preguntas / maximo) * 100}%`, minHeight: semana.preguntas ? 4 : 0 }}>
                {partes.map((valor, i) =>
                  valor > 0 ? <div key={serie[i].id} style={{ height: `${(valor / semana.preguntas) * 100}%`, background: serie[i].color }} /> : null,
                )}
                {otros > 0 && <div style={{ height: `${(otros / semana.preguntas) * 100}%`, background: COLORES_TEMA[4] }} />}
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-2 flex gap-2">
        {semanas.map((semana) => (
          <span key={semana.inicio} className="flex-1 text-center text-[11px] text-[#44608f]">
            {dia.format(new Date(`${semana.inicio}T00:00:00Z`))}
          </span>
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[#44608f]">
        {serie.map((item) => (
          <li key={item.id} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-2 w-2 rounded-full" style={{ background: item.color }} />
            {item.nombre}
          </li>
        ))}
        <li className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2 w-2 rounded-full" style={{ background: COLORES_TEMA[4] }} />
          Otros
        </li>
      </ul>
      <p className="mt-4 text-sm leading-6 text-[#44608f]">{periodo}</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#44608f]">Sube en este tramo</p>
          {suben.length === 0 ? <p className="mt-1 text-sm text-[#44608f]">Ningún tema sube.</p> : (
            <ul className="mt-1 space-y-1 text-sm">
              {suben.map((fila) => (
                <li key={fila.id} className="flex justify-between gap-3">
                  <span>{fila.nombre}</span>
                  <span className="tabular-nums text-[#b45309]" title={`${fila.antes} en el tramo anterior, ${fila.ahora} en este`}>+{fila.delta}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#44608f]">Baja en este tramo</p>
          {bajan.length === 0 ? <p className="mt-1 text-sm text-[#44608f]">Ningún tema baja.</p> : (
            <ul className="mt-1 space-y-1 text-sm">
              {bajan.map((fila) => (
                <li key={fila.id} className="flex justify-between gap-3">
                  <span>{fila.nombre}</span>
                  <span className="tabular-nums text-[#0061ff]" title={`${fila.antes} en el tramo anterior, ${fila.ahora} en este`}>{fila.delta}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

function Barra({ etiqueta, valor, maximo, detalle }: { etiqueta: string; valor: number; maximo: number; detalle?: string }) {
  return (
    <li className="text-sm" title={`${etiqueta}: ${valor}`}>
      <div className="flex justify-between gap-3">
        <span>{etiqueta}</span>
        <span className="tabular-nums text-[#44608f]">{valor}{detalle ? ` · ${detalle}` : ""}</span>
      </div>
      <div className="mt-1 h-2 rounded-full bg-[#eef3fc]">
        <div className="h-2 rounded-full" style={{ width: `${maximo ? (valor / maximo) * 100 : 0}%`, minWidth: valor ? 4 : 0, background: AZUL }} />
      </div>
    </li>
  );
}

function Revisar({ consulta }: { consulta: Consulta }) {
  if (!consulta.turnoId) return null;
  // La key con el estado reinicia el botón cuando el refresco trae el valor nuevo.
  return <RevisarCliente key={`${consulta.turnoId}-${String(consulta.validado)}`} turnoId={consulta.turnoId} validado={consulta.validado} />;
}

function serieDeTemas(semanas: Datos["semanas"]) {
  const totales = new Map<string, { nombre: string; n: number }>();
  for (const semana of semanas) {
    for (const punto of semana.porTema) {
      const previo = totales.get(punto.id) ?? { nombre: punto.nombre, n: 0 };
      previo.n += punto.n;
      totales.set(punto.id, previo);
    }
  }
  const top = [...totales.entries()].sort((a, b) => b[1].n - a[1].n).slice(0, 4);
  return top.map(([id, valor], i) => ({ id, nombre: valor.nombre, color: COLORES_TEMA[i] }));
}

function partesDeSemana(puntos: PuntoTema[], serie: { id: string }[]) {
  const ids = new Set(serie.map((item) => item.id));
  const partes = serie.map((item) => puntos.find((punto) => punto.id === item.id)?.n ?? 0);
  const otros = puntos.filter((punto) => !ids.has(punto.id)).reduce((suma, punto) => suma + punto.n, 0);
  return { partes, otros };
}

function repartoDeTemas(semanas: Datos["semanas"]) {
  const serie = serieDeTemas(semanas);
  const partes = serie.map((item) => ({ ...item, n: 0 }));
  let otros = 0;
  let total = 0;
  for (const semana of semanas) {
    total += semana.preguntas;
    const corte = partesDeSemana(semana.porTema, serie);
    corte.partes.forEach((n, i) => {
      partes[i].n += n;
    });
    otros += corte.otros;
  }
  const filas = partes.filter((fila) => fila.n > 0);
  if (otros > 0) filas.push({ id: "otros", nombre: "Otros", color: COLORES_TEMA[4], n: otros });
  return { total, filas };
}

function Reparto({ semanas }: { semanas: Datos["semanas"] }) {
  const { total, filas } = repartoDeTemas(semanas);
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#44608f]">Parte de las preguntas</p>
      <p className="mt-1 text-sm leading-6 text-[#44608f]">Cuántas preguntas caen en cada tema, sobre el total de estas 8 semanas.</p>
      {total === 0 ? (
        <p className="mt-3 text-sm text-[#44608f]">Sin preguntas en estas 8 semanas.</p>
      ) : (
        <ul className="mt-3 space-y-3">
          {filas.map((fila) => (
            <li key={fila.id} className="text-sm" title={`${fila.n} de ${total} preguntas`}>
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex min-w-0 items-center gap-1.5">
                  <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: fila.color }} />
                  <span className="truncate">{fila.nombre}</span>
                </span>
                <span className="shrink-0 tabular-nums text-[#44608f]">{fila.n} · {pct(fila.n / total)}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Panel({ datos, directorio, enlaceAlumno }: {
  datos: Datos;
  directorio: Directorio;
  enlaceAlumno: (codigo: string) => string;
}) {
  const { resumen, temas, frecuentes, vacios, semanas, tendencia, tendenciaPeriodo, alumnos, ayuda, valoraciones, erroresIA, acciones, historico, incompatibles } = datos;
  const historial = historialRevisado(erroresIA);
  const maxPolitica = Math.max(1, ...ayuda.porPolitica.map((p) => p.n));
  const guiadas = ayuda.pistas + ayuda.soluciones;
  const maxPreguntas = Math.max(1, ...temas.map((t) => t.preguntas));
  const maxSemana = Math.max(1, ...semanas.map((s) => s.preguntas));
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
                <EnlaceDetalle id={accion.ancla} className="shrink-0 text-sm font-semibold text-[#67e7ff] hover:underline">
                  Ver detalle
                </EnlaceDetalle>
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
        <Tile valor={String(resumen.alumnos)} etiqueta="Alumnos" detalle={`${resumen.alumnosSemana} ${resumen.notaActivos}`} />
        <Tile
          valor={String(resumen.preguntas)}
          etiqueta="Preguntas"
          detalle={`${resumen.preguntasSemana} en los últimos 7 días · ${resumen.conversaciones} ${resumen.conversaciones === 1 ? "conversación" : "conversaciones"}`}
        />
        <Tile
          valor={pct(resumen.tasa)}
          etiqueta="Acierto en prácticas"
          detalle={resumen.ventanaDias
            ? `${resumen.aciertos} de ${resumen.respuestas} con fecha en ${resumen.ventanaDias} días`
            : `${resumen.aciertos} de ${resumen.respuestas} respuestas`}
        />
        <Tile valor={String(resumen.sinSoporte)} etiqueta="Sin respaldo en el manual" detalle="Preguntas que Pluma no pudo responder" />
      </div>
      <ElegirMetrica opciones={METRICAS} />
      {alumnos.length > 0 && Object.keys(directorio).length === 0 && (
        <p className="text-sm leading-6 text-[#9a3412]">No se pudieron preparar los nombres. Recarga la página. El correo no se muestra.</p>
      )}
      {(historico.respuestas > 0 || incompatibles > 0) && (
        <p className="text-sm leading-6 text-[#44608f]">
          {historico.respuestas > 0 && (
            <>Serie histórica sin fecha de intento: {historico.aciertos} de {historico.respuestas} respuestas ({historico.alumnos} {historico.alumnos === 1 ? "alumno" : "alumnos"}). No entra en los {resumen.ventanaDias ?? 120} días. </>
          )}
          {incompatibles > 0 && (
            <>{incompatibles} {incompatibles === 1 ? "prueba incompatible quedó" : "pruebas incompatibles quedaron"} fuera del cálculo.</>
          )}
        </p>
      )}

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

      <Seccion
        id="errores-ia"
        titulo="Errores en las conversaciones (detectados por IA)"
        ayuda="La IA revisa lo que escriben los alumnos y marca errores de lengua. Revísalos: solo los que confirmes llegan a las acciones sugeridas y al repaso del alumno."
      >
        {erroresIA.etiquetados === 0 ? (
          <Vacio texto="Todavía no hay conversaciones etiquetadas. El etiquetado corre cada 3 horas." />
        ) : (
          <div className="space-y-6">
            <p className="text-sm text-[#44608f]">{rotuloRevisionIA(erroresIA.confirmados, erroresIA.revisados)}</p>
            {erroresIA.grupos.length === 0 ? (
              <Vacio texto={erroresIA.descartes.length > 0
                ? "No quedan errores vigentes. Los descartes siguen en el historial."
                : "La IA no encontró errores en lo que escribieron los alumnos."} />
            ) : (
              <ul className="space-y-3">
                {erroresIA.grupos.map((grupo) => (
                  <li key={grupo.tipo} className="rounded-2xl border border-[#d4e1f7] p-4">
                    <p className="font-semibold">
                      {grupo.tipo}{" "}
                      <span className="font-normal text-[#44608f]">
                        · {grupo.casos.length} {grupo.casos.length === 1 ? "caso" : "casos"}, {grupo.alumnos} {grupo.alumnos === 1 ? "alumno" : "alumnos"}, {grupo.confirmados} confirmados
                      </span>
                    </p>
                    <p className="mt-1 text-sm text-[#44608f]">
                      {[...new Set(grupo.casos.map((c) => c.detalle).filter(Boolean))].slice(0, 4).join(" · ")}
                    </p>
                  </li>
                ))}
              </ul>
            )}
            {erroresIA.pendientes.length > 0 && (
              <div>
                <p className="font-semibold">Por revisar ({erroresIA.pendientes.length})</p>
                <ul className="mt-3 space-y-3">
                  {erroresIA.pendientes.slice(0, 8).map((consulta) => (
                    <li key={consulta.turnoId} className="rounded-2xl border border-[#d4e1f7] p-4 text-sm leading-6">
                      <Link href={enlaceSesion(consulta.sesionId)} className="hover:text-[#0061ff] hover:underline">{recorte(consulta.texto)}</Link>
                      <p className="mt-1">
                        <span className="font-semibold">{consulta.tipoError}</span>
                        {consulta.detalle ? <span className="text-[#44608f]"> · {consulta.detalle}</span> : null}
                      </p>
                      <div className="mt-2"><Revisar consulta={consulta} /></div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {historial.length > 0 && (
              <details className="text-sm">
                <summary className="cursor-pointer text-[#0061ff]">Ver los casos que ya revisaste</summary>
                <ul className="mt-3 space-y-3">
                  {historial.slice(0, 20).map((consulta) => (
                    <li key={consulta.turnoId} className="rounded-2xl border border-[#eef3fc] p-3 leading-6">
                      <p>{recorte(consulta.texto, 160)}</p>
                      <p className="text-[#44608f]">{consulta.tipoError}{consulta.detalle ? ` · ${consulta.detalle}` : ""}</p>
                      <Revisar consulta={consulta} />
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}
      </Seccion>

        <Seccion
          id="frecuentes"
          titulo="Preguntas frecuentes"
          ayuda="Preguntas parecidas agrupadas por significado (o por palabras en común si aún no se etiquetaron), ordenadas por cuántos alumnos las hicieron. Si un grupo junta temas, se listan; el principal es el más frecuente."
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
                      {grupo.tema.nombre}
                      {grupo.temas.length > 1 ? ` · abarca ${grupo.temas.map((tema) => tema.nombre).join(", ")}` : ""}
                      {" "}· {grupo.alumnos} {grupo.alumnos === 1 ? "alumno" : "alumnos"}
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

        <Seccion
          id="ayuda"
          titulo="Cómo piden ayuda"
          ayuda="Qué tipo de respuesta dio Pluma. Pedir la solución sin intentar se asocia a aprender menos; las pistas, a aprender más."
        >
          {ayuda.respuestas === 0 ? (
            <Vacio texto="Sin datos todavía: se registra desde esta versión, en cada respuesta nueva." />
          ) : (
            <div className="space-y-5">
              <ul className="space-y-3">
                {ayuda.porPolitica.map((fila) => (
                  <Barra key={fila.politica} etiqueta={fila.nombre} valor={fila.n} maximo={maxPolitica} />
                ))}
              </ul>
              {guiadas > 0 && (
                <p className="text-sm leading-6">
                  En ejercicios guiados, Pluma dio <span className="font-semibold">{ayuda.pistas}</span> {ayuda.pistas === 1 ? "pista" : "pistas"} y explicó la solución{" "}
                  <span className="font-semibold">{ayuda.soluciones}</span> {ayuda.soluciones === 1 ? "vez" : "veces"} ({pct(ayuda.soluciones / guiadas)}).
                </p>
              )}
              {ayuda.resueltoSolo + ayuda.resueltoPluma > 0 && (
                <p className="text-sm leading-6 text-[#44608f]">
                  Según la IA, el alumno llegó solo a la respuesta {ayuda.resueltoSolo} {ayuda.resueltoSolo === 1 ? "vez" : "veces"} y Pluma le dio la solución {ayuda.resueltoPluma} {ayuda.resueltoPluma === 1 ? "vez" : "veces"}.
                </p>
              )}
              {ayuda.alumnosSolucion.length > 0 && (
                <div>
                  <p className="text-sm font-semibold">Piden la solución con más frecuencia</p>
                  <ul className="mt-2 space-y-1 text-sm">
                    {ayuda.alumnosSolucion.slice(0, 5).map((fila) => {
                      const identidad = presentar(directorio, fila.alumno);
                      return (
                        <li key={identidad.codigo || fila.sesionId} className="flex items-center justify-between gap-3">
                          <Identidad nombre={identidad.nombre} codigo={identidad.codigo} href={identidad.codigo ? enlaceAlumno(identidad.codigo) : undefined} />
                          <span className="shrink-0 tabular-nums text-[#44608f]">{fila.soluciones} soluciones · {fila.pistas} pistas</span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Seccion>

        <Seccion
          id="valoraciones"
          titulo="Valoración de las respuestas"
          ayuda="Lo que marcan los alumnos con 👍 y 👎. Las respuestas con 👎 conviene leerlas: pueden ser confusas o incorrectas."
        >
          {valoraciones.utiles + valoraciones.noUtiles === 0 ? (
            <Vacio texto="Ningún alumno ha valorado respuestas todavía." />
          ) : (
            <div className="space-y-5">
              <p className="text-sm">
                <span className="font-semibold">{valoraciones.utiles}</span> «me sirvió» ·{" "}
                <span className="font-semibold">{valoraciones.noUtiles}</span> «no me sirvió»
                <span className="text-[#44608f]"> ({pct(valoraciones.utiles / (valoraciones.utiles + valoraciones.noUtiles))} útiles)</span>
              </p>
              <ul className="space-y-1 text-sm">
                {valoraciones.porTema.slice(0, 6).map((fila) => (
                  <li key={fila.tema.id} className="flex justify-between gap-3">
                    <span>{fila.tema.nombre}</span>
                    <span className="tabular-nums text-[#44608f]">👍 {fila.utiles} · 👎 {fila.noUtiles}</span>
                  </li>
                ))}
              </ul>
              {valoraciones.malas.length > 0 && (
                <div>
                  <p className="text-sm font-semibold">Preguntas cuya respuesta no sirvió</p>
                  <ul className="mt-2 space-y-2 text-sm leading-6">
                    {valoraciones.malas.slice(0, 6).map((consulta, i) => (
                      <li key={`${consulta.sesionId}-${i}`}>
                        <Link href={enlaceSesion(consulta.sesionId)} className="hover:text-[#0061ff] hover:underline">{recorte(consulta.texto, 160)}</Link>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Seccion>

      <Seccion
        id="uso"
        titulo="Tendencia por tema"
        ayuda="La altura de cada barra es la cantidad de preguntas de esa semana. La subida y la bajada comparan esta semana hasta ahora con el mismo día y hora de la semana anterior."
      >
        <div className="grid gap-8 lg:grid-cols-[2fr_1fr]">
          <Tendencia semanas={semanas} maximo={maxSemana} tendencia={tendencia} periodo={tendenciaPeriodo} />
          <Reparto semanas={semanas} />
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
              {alumnos.map((fila) => {
                const identidad = presentar(directorio, fila.alumno);
                return (
                <tr key={identidad.codigo || fila.sesionReciente} className="border-t border-[#eef3fc]">
                  <td className="py-2.5 pr-4">
                    <Identidad nombre={identidad.nombre} codigo={identidad.codigo} href={identidad.codigo ? enlaceAlumno(identidad.codigo) : undefined} />
                    {fila.sesionReciente ? (
                      <Link href={enlaceSesion(fila.sesionReciente)} className="mt-0.5 inline-block text-xs font-semibold text-[#0061ff] hover:underline">Conversación</Link>
                    ) : null}
                  </td>
                  <td className="py-2.5 text-right tabular-nums">{fila.preguntas}</td>
                  <td className="py-2.5 pl-6"><Acierto tasa={fila.tasa} respuestas={fila.respuestas} /></td>
                  <td className="py-2.5 pr-4 text-[#44608f]">{fila.temasDificiles.map((t) => t.nombre).join(", ") || "—"}</td>
                  <td className="py-2.5 text-[#44608f]">{fila.ultimo ? fechaHora.format(new Date(fila.ultimo)) : "—"}</td>
                </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Seccion>
    </div>
  );
}
