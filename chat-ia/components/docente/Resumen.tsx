import Link from "next/link";
import { presentar, type Directorio } from "@/lib/alias";
import { ErrorParaClase, type ErrorVisible } from "@/components/docente/ErrorParaClase";
import { Identidad } from "@/components/docente/Identidad";
import { Proximamente } from "@/components/docente/Proximamente";
import type { Panel } from "@/lib/panel";
import type { PanelPractica } from "@/lib/practica-panel";
import {
  alumnosApoyo,
  erroresParaClase,
  focoDeClase,
  temasDificiles,
  textoParaCopiar,
  tonoAcierto,
  type Tono,
} from "@/lib/resumen-docente";
import { paginasDeTema } from "@/lib/temas";

const COLOR: Record<Tono, string> = { bajo: "#c0392b", medio: "#b45309", alto: "#1e8a4c", sin: "#9fb0cf" };

function pct(valor: number | null) {
  return valor === null ? "—" : `${Math.round(valor * 100)} %`;
}

function Tarjeta({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`rounded-3xl border border-[#d4e1f7] bg-white p-6 ${className}`}>{children}</section>;
}

function Cifra({ etiqueta, valor, detalle, color }: { etiqueta: string; valor: string; detalle: string; color?: string }) {
  return (
    <div className="rounded-3xl border border-[#d4e1f7] bg-white px-5 py-4">
      <p className="text-xs text-[#44608f]">{etiqueta}</p>
      <p className="mt-1 text-4xl font-bold tabular-nums" style={{ color: color ?? "#00286b", fontFamily: "var(--font-display)" }}>{valor}</p>
      <p className="mt-1 text-xs leading-5 text-[#44608f]">{detalle}</p>
    </div>
  );
}

const boton = "rounded-xl px-4 py-2 text-sm font-semibold transition";
const botonClaro = `${boton} border border-[#d4e1f7] bg-white text-[#00286b] hover:border-[#0061ff] hover:text-[#0061ff]`;

export function Resumen({ datos, practica, directorio, enlace, enlaceAlumno }: {
  datos: Panel;
  practica: PanelPractica | null;
  directorio: Directorio;
  enlace: (vista: string, ancla?: string) => string;
  enlaceAlumno: (codigo: string) => string;
}) {
  const { resumen } = datos;
  const foco = focoDeClase(datos);
  const dificiles = temasDificiles(datos.temas);
  const apoyo = alumnosApoyo(datos, practica);
  const errores: ErrorVisible[] = erroresParaClase(datos.temas).map((error) => ({
    etiqueta: `${error.tema.nombre} · ${error.veces} ${error.veces === 1 ? "error" : "errores"}`,
    enunciado: error.enunciado,
    correcta: error.correcta,
    copia: textoParaCopiar(error),
  }));
  const tonoTasa = tonoAcierto(resumen.tasa);

  return (
    <div className="space-y-5">
      <section className="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-[#0e1f45] px-7 py-7 text-white">
        <div className="min-w-0 max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#67e7ff]">Para la próxima clase</p>
          {foco ? (
            <>
              <h2 className="mt-2 text-2xl font-bold leading-tight" style={{ fontFamily: "var(--font-display)" }}>{foco.titulo}</h2>
              <p className="mt-2 text-sm leading-6 text-white/80">{foco.detalle}</p>
            </>
          ) : (
            <p className="mt-2 text-sm leading-6 text-white/80">
              Todavía no hay datos suficientes para sugerir un tema. Aparece cuando los alumnos hacen preguntas y prácticas.
            </p>
          )}
        </div>
        {foco && (
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:min-w-[15rem]">
            <Link href={enlace("temas", "errores")} className={`${boton} bg-white text-center text-[#00286b] hover:bg-[#e7f0ff]`}>
              Ver ejemplos para la clase
            </Link>
            <Proximamente className={`${boton} w-full border border-white/30 text-white hover:bg-white/10`}>Marcar como trabajado</Proximamente>
          </div>
        )}
      </section>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Cifra etiqueta="Alumnos activos" valor={String(resumen.alumnosSemana)} detalle="últimos 7 días" />
        <Cifra etiqueta="Preguntas" valor={String(resumen.preguntas)}
          detalle={`en ${resumen.conversaciones} ${resumen.conversaciones === 1 ? "conversación" : "conversaciones"}`} />
        <Cifra etiqueta="Acierto en prácticas" valor={pct(resumen.tasa)} color={tonoTasa === "sin" ? undefined : COLOR[tonoTasa]}
          detalle={`${resumen.aciertos} de ${resumen.respuestas} ${resumen.respuestas === 1 ? "respuesta" : "respuestas"}`} />
        <Cifra etiqueta="Sin respaldo en el manual" valor={String(resumen.sinSoporte)} color={resumen.sinSoporte > 0 ? "#b45309" : undefined}
          detalle="preguntas que EDÜKA no pudo responder" />
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr]">
        <Tarjeta>
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-lg font-bold">Temas más difíciles</h2>
            <Link href={enlace("temas", "temas")} className="text-sm font-semibold text-[#0061ff] hover:underline">Ver todos los temas</Link>
          </div>
          {dificiles.length === 0 ? (
            <p className="mt-4 rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">Sin preguntas ni prácticas en este periodo.</p>
          ) : (
            <ul className="mt-4 space-y-4">
              {dificiles.map((fila) => (
                <li key={fila.tema.id} className="grid grid-cols-[minmax(0,13rem)_1fr_6.5rem] items-center gap-4"
                  title={`${fila.preguntas} preguntas · ${fila.respuestas} respuestas en prácticas`}>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold">{fila.tema.nombre}</p>
                    <p className="text-xs text-[#44608f]">{fila.tema.bloque}, {paginasDeTema(fila.tema)}</p>
                  </div>
                  <div className="h-2.5 rounded-full bg-[#eef3fc]">
                    <div className="h-2.5 rounded-full" style={{ width: `${fila.ancho}%`, background: COLOR[fila.tono] }} />
                  </div>
                  <p className="text-right text-xs font-semibold tabular-nums" style={{ color: fila.tono === "sin" ? "#44608f" : COLOR[fila.tono] }}>
                    {fila.tasa === null ? <span className="font-normal">sin prácticas</span> : `${pct(fila.tasa)} acierto`}
                  </p>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-5 text-xs leading-5 text-[#44608f]">
            El largo de la barra es la cantidad de preguntas. El color muestra el acierto: rojo bajo 50 %, ámbar entre 50 % y 70 %, verde desde 70 %.
          </p>
        </Tarjeta>

        <Tarjeta className="flex flex-col">
          <h2 className="text-lg font-bold">Alumnos que necesitan apoyo</h2>
          {apoyo.length === 0 ? (
            <p className="mt-4 rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">Nadie necesita apoyo por ahora.</p>
          ) : (
            <ul className="mt-4 space-y-2.5">
              {apoyo.slice(0, 4).map((fila, indice) => {
                const identidad = presentar(directorio, fila.alumno);
                return (
                  // La clave viaja en el HTML: nunca el correo.
                  <li key={identidad.codigo || `apoyo-${indice}`} className="flex items-center justify-between gap-3 rounded-2xl bg-[#f5f8ff] px-4 py-3">
                    <div className="min-w-0 text-sm">
                      <Identidad nombre={identidad.nombre} codigo="" href={identidad.codigo ? enlaceAlumno(identidad.codigo) : undefined} />
                      <p className="text-xs text-[#44608f]">{fila.detalle}</p>
                    </div>
                    <span className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-semibold ${fila.motivo === "apoyo" ? "bg-[#fde3e0] text-[#a5281b]" : "bg-[#fff1d6] text-[#8a5a00]"}`}>
                      {fila.motivo === "apoyo" ? "Necesita apoyo" : "Abusa de pistas"}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
          <Link href={enlace("alumnos")} className="mt-auto pt-5 text-sm font-semibold text-[#0061ff] hover:underline">
            Ver todos los alumnos{apoyo.length > 4 ? ` (${apoyo.length} necesitan apoyo)` : ""}
          </Link>
        </Tarjeta>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Tarjeta>
          <h2 className="text-lg font-bold">Un error para llevar a clase</h2>
          <ErrorParaClase errores={errores} />
        </Tarjeta>
        <Tarjeta className="flex flex-col">
          <h2 className="text-lg font-bold">Lo que el manual no cubre</h2>
          <p className="mt-3 text-sm leading-6">
            {resumen.sinSoporte === 0
              ? "Todas las preguntas de este periodo encontraron respaldo en el manual."
              : `${resumen.sinSoporte} ${resumen.sinSoporte === 1 ? "pregunta quedó" : "preguntas quedaron"} sin respaldo. Pueden pedir material nuevo o estar fuera del curso.`}
          </p>
          {resumen.sinSoporte > 0 && (
            <div className="mt-auto flex flex-wrap gap-2 pt-5">
              <Link href={enlace("temas", "vacios")} className={botonClaro}>
                Ver por tema y fecha
              </Link>
              <Proximamente className={botonClaro}>Marcar como revisado</Proximamente>
            </div>
          )}
        </Tarjeta>
      </div>

      <section className="flex flex-wrap items-center justify-between gap-4 rounded-3xl bg-[#e7eefb] px-6 py-5">
        <div>
          <p className="font-semibold">Resumen semanal por correo</p>
          <p className="text-xs text-[#44608f]">Cada lunes recibirías la sugerencia de clase y los 3 temas más difíciles.</p>
        </div>
        <Proximamente className="inline-flex items-center gap-2 text-sm font-semibold text-[#44608f]">
          Desactivado
          <span className="relative inline-block h-5 w-9 rounded-full bg-[#c5d0e6]">
            <span className="absolute left-0.5 top-0.5 h-4 w-4 rounded-full bg-white shadow" />
          </span>
        </Proximamente>
      </section>

      <nav className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm" aria-label="Más en Actividad">
        <span className="text-[#44608f]">También en Actividad:</span>
        <Link href={enlace("actividad", "practica")} className="font-semibold text-[#0061ff] hover:underline">Práctica paso a paso</Link>
        <Link href={enlace("actividad", "metricas-quizzes")} className="font-semibold text-[#0061ff] hover:underline">Quizzes</Link>
        <Link href={enlace("actividad", "metricas-fotos")} className="font-semibold text-[#0061ff] hover:underline">Textos manuscritos</Link>
        <span className="text-[#c5d0e6]">·</span>
        <Link href={enlace("actividad", "valoraciones")} className="font-semibold text-[#0061ff] hover:underline">Calidad del tutor</Link>
      </nav>
    </div>
  );
}
