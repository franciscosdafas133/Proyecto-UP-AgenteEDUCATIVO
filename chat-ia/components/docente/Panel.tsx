import { presentar, type Directorio } from "@/lib/alias";
import { Desplegable } from "@/components/docente/Desplegable";
import { Identidad } from "@/components/docente/Identidad";
import type { Panel as Datos, PuntoTema } from "@/lib/panel";
import { paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { paginasDeTema, SIN_TEMA } from "@/lib/temas";

// Secciones de las pestañas Temas y errores, Alumnos y Actividad de la sala del docente.

const AZUL = "#0061ff";
const AMBAR = "#b45309";
const BAJO = 0.6;
const COLORES_TEMA = ["#0061ff", "#67e7ff", "#b45309", "#7a1f34", "#c5d0e6"];

const dia = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", timeZone: "UTC" });
const fechaHora = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });

function pct(valor: number | null) {
  return valor === null ? "—" : `${Math.round(valor * 100)} %`;
}

function Seccion({ id, titulo, ayuda, children }: { id: string; titulo: string; ayuda: string; children: React.ReactNode }) {
  return <Desplegable id={id} titulo={titulo} ayuda={ayuda}>{children}</Desplegable>;
}

function Vacio({ texto }: { texto: string }) {
  return <p className="rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">{texto}</p>;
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

export function TemasYErrores({ datos }: { datos: Datos }) {
  const { resumen, temas, vacios, erroresIA, historico, incompatibles } = datos;
  const maxPreguntas = Math.max(1, ...temas.map((t) => t.preguntas));
  const conErrores = temas.filter((t) => t.fallos.length > 0).sort((a, b) => b.fallos.length - a.fallos.length);
  const conPracticas = temas.some((t) => t.respuestas > 0);

  return (
    <div className="space-y-5">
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
        ayuda="El tema sale de las páginas del manual que EDÜKA usó para responder. El acierto sale de las prácticas de opción múltiple."
      >
        {temas.length === 0 ? (
          <Vacio texto="Sin preguntas todavía." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-[0.12em] text-[#44608f]">
                  <th className="pb-2 font-semibold">Tema</th>
                  <th className="w-[38%] pb-2 font-semibold">Preguntas</th>
                  <th className="pb-2 pl-4 text-right font-semibold">Alumnos</th>
                  <th className="pb-2 pl-6 font-semibold">Acierto</th>
                </tr>
              </thead>
              <tbody>
                {temas.map((fila) => (
                  <tr key={fila.tema.id} className="border-t border-[#eef3fc]">
                    <td className="py-2.5 pr-4">
                      <span className="font-semibold">{fila.tema.nombre}</span>
                      <span className="block text-xs text-[#44608f]">
                        {fila.tema.id === SIN_TEMA.id
                          ? "Saludos, dudas generales o fuera del curso"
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
                    <td className="py-2.5 pl-4 text-right tabular-nums">{fila.alumnos}</td>
                    <td className="py-2.5 pl-6"><Acierto tasa={fila.tasa} respuestas={fila.respuestas} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
                      {fallo.porQue && <p className="mt-1 text-xs text-[#44608f]">{paginasImpresasEnTexto(fallo.porQue)}</p>}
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
        ayuda="La IA revisa lo que escriben los alumnos y marca errores de lengua. El equipo de EDÜKA confirma cada caso; solo lo confirmado llega al repaso del alumno."
      >
        {erroresIA.etiquetados === 0 ? (
          <Vacio texto="Todavía no hay conversaciones etiquetadas. El etiquetado corre cada 3 horas." />
        ) : (
          <div className="space-y-6">
            <p className="text-sm text-[#44608f]">El equipo revisó {erroresIA.revisados} {erroresIA.revisados === 1 ? "caso" : "casos"} y confirmó {erroresIA.confirmados}.</p>
            {erroresIA.grupos.length === 0 ? (
              <Vacio texto={erroresIA.descartes.length > 0
                ? "No quedan errores vigentes: el equipo descartó los que marcó la IA."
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
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Seccion>

        <Seccion
          id="vacios"
          titulo="Vacíos del material"
          ayuda="Preguntas que el manual no cubre, por tema y fecha. Pueden pedir material nuevo o estar fuera del curso."
        >
          {vacios.length === 0 ? (
            <Vacio texto="Ninguna pregunta quedó sin respaldo." />
          ) : (
            <ul className="space-y-3">
              {vacios.slice(0, 10).map((consulta, i) => (
                <li key={`${consulta.sesionId}-${i}`} className="text-sm leading-6">
                  {consulta.tema.nombre}
                  <p className="text-xs text-[#44608f]">{fechaHora.format(new Date(consulta.creado))}</p>
                </li>
              ))}
            </ul>
          )}
        </Seccion>
    </div>
  );
}

export function ComoPidenAyuda({ datos, directorio, enlaceAlumno }: {
  datos: Datos;
  directorio: Directorio;
  enlaceAlumno: (id: string) => string;
}) {
  const { ayuda } = datos;
  const maxPolitica = Math.max(1, ...ayuda.porPolitica.map((p) => p.n));
  const guiadas = ayuda.pistas + ayuda.soluciones;
  return (
        <Seccion
          id="ayuda"
          titulo="Cómo piden ayuda"
          ayuda="Qué tipo de respuesta dio EDÜKA. Pedir la solución sin intentar se asocia a aprender menos; las pistas, a aprender más."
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
                  En ejercicios guiados, EDÜKA dio <span className="font-semibold">{ayuda.pistas}</span> {ayuda.pistas === 1 ? "pista" : "pistas"} y explicó la solución{" "}
                  <span className="font-semibold">{ayuda.soluciones}</span> {ayuda.soluciones === 1 ? "vez" : "veces"} ({pct(ayuda.soluciones / guiadas)}).
                </p>
              )}
              {ayuda.resueltoSolo + ayuda.resueltoPluma > 0 && (
                <p className="text-sm leading-6 text-[#44608f]">
                  Según la IA, el alumno llegó solo a la respuesta {ayuda.resueltoSolo} {ayuda.resueltoSolo === 1 ? "vez" : "veces"} y EDÜKA le dio la solución {ayuda.resueltoPluma} {ayuda.resueltoPluma === 1 ? "vez" : "veces"}.
                </p>
              )}
              {ayuda.alumnosSolucion.length > 0 && (
                <div>
                  <p className="text-sm font-semibold">Piden la solución con más frecuencia</p>
                  <ul className="mt-2 space-y-1 text-sm">
                    {ayuda.alumnosSolucion.slice(0, 5).map((fila) => {
                      const identidad = presentar(directorio, fila.alumno);
                      return (
                        <li key={identidad.id || fila.sesionId} className="flex flex-wrap items-center justify-between gap-x-3">
                          <div className="min-w-0">
                            <Identidad {...identidad} href={identidad.id ? enlaceAlumno(identidad.id) : undefined} />
                          </div>
                          <span className="shrink-0 tabular-nums text-[#44608f]">
                            {fila.soluciones} {fila.soluciones === 1 ? "solución" : "soluciones"} · {fila.pistas} {fila.pistas === 1 ? "pista" : "pistas"}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Seccion>
  );
}

// La valoración sigue el periodo elegido; la tendencia usa `serie`, que siempre cubre 8 semanas.
export function CalidadYTendencia({ datos, serie }: { datos: Datos; serie: Datos }) {
  const { valoraciones } = datos;
  const { semanas, tendencia, tendenciaPeriodo } = serie;
  const maxSemana = Math.max(1, ...semanas.map((s) => s.preguntas));
  return (
    <>
        <Seccion
          id="valoraciones"
          titulo="Valoración de las respuestas"
          ayuda="Lo que marcan los alumnos con 👍 y 👎."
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
    </>
  );
}

export function TablaAlumnos({ datos, directorio, enlaceAlumno }: {
  datos: Datos;
  directorio: Directorio;
  enlaceAlumno: (id: string) => string;
}) {
  const { alumnos } = datos;
  return (
    <>
      {alumnos.length > 0 && Object.keys(directorio).length === 0 && (
        <p className="text-sm leading-6 text-[#9a3412]">No se pudieron cargar los nombres: por ahora sale el correo de cada alumno. Recarga la página.</p>
      )}
      <Seccion
        id="alumnos"
        titulo="Alumnos"
        ayuda="Primero quienes aciertan menos en las prácticas. Un tema difícil es uno con menos de la mitad de aciertos."
      >
        {alumnos.length === 0 ? (
          <Vacio texto="Sin alumnos todavía." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-[0.12em] text-[#44608f]">
                  <th className="pb-2 pr-4 font-semibold">Alumno</th>
                  <th className="pb-2 text-right font-semibold">Preguntas</th>
                  <th className="pb-2 pl-6 pr-4 font-semibold">Acierto</th>
                  <th className="pb-2 pr-4 font-semibold">Temas difíciles</th>
                  <th className="pb-2 font-semibold">Último uso</th>
                </tr>
              </thead>
              <tbody>
                {alumnos.map((fila) => {
                  const identidad = presentar(directorio, fila.alumno);
                  return (
                  <tr key={identidad.id || fila.sesionReciente} className="border-t border-[#eef3fc]">
                    <td className="py-2.5 pr-4">
                      <div className="min-w-40"><Identidad {...identidad} href={identidad.id ? enlaceAlumno(identidad.id) : undefined} /></div>
                    </td>
                    <td className="py-2.5 text-right tabular-nums">{fila.preguntas}</td>
                    <td className="py-2.5 pl-6 pr-4"><Acierto tasa={fila.tasa} respuestas={fila.respuestas} /></td>
                    <td className="py-2.5 pr-4 text-[#44608f]">{fila.temasDificiles.map((t) => t.nombre).join(", ") || "—"}</td>
                    <td className="py-2.5 text-[#44608f]">{fila.ultimo ? fechaHora.format(new Date(fila.ultimo)) : "—"}</td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Seccion>
    </>
  );
}
