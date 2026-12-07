import Link from "next/link";
import { redirect } from "next/navigation";
import { armarPanel, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import { obtenerPerfil } from "@/lib/perfil";
import { createClient } from "@/lib/supabase/server";
import { paginasDeTema, SIN_TEMA } from "@/lib/temas";

// «Tu repaso»: la misma analítica del docente, devuelta al alumno sobre sus propios datos
// (Wise 2014: la analítica le sirve al alumno cuando se integra en su actividad).

function pct(valor: number) {
  return `${Math.round(valor * 100)} %`;
}

function practicar(tema: string) {
  return `/?pedir=${encodeURIComponent(`Hazme un quiz de 5 preguntas sobre ${tema}.`)}#chat`;
}

function pasoAPaso(temaId: string) {
  return `/?practicar=${encodeURIComponent(temaId)}`;
}

export default async function Repaso() {
  const { user, perfil } = await obtenerPerfil();
  if (!user) redirect("/login");
  if (perfil?.rol === "docente") redirect("/docente");

  const supabase = await createClient();
  // RLS: el alumno solo lee los turnos de sus sesiones.
  const [turnos, pruebas, errores] = await Promise.all([
    supabase
      .from("turnos")
      .select("id, sesion_id, rol, texto_anonimizado, paginas_recuperadas, creado")
      .order("creado", { ascending: true })
      .limit(2000),
    supabase.rpc("mis_pruebas"),
    supabase.rpc("mis_errores"),
  ]);
  if (turnos.error) console.error("repaso turnos", turnos.error.code);
  if (pruebas.error) console.error("repaso pruebas", pruebas.error.code);
  if (errores.error) console.error("repaso errores", errores.error.code);

  const filas: FilaTurno[] = (turnos.data ?? []).map((t) => ({
    turno_id: t.id,
    sesion_id: t.sesion_id,
    alumno: "yo",
    de_demo: false,
    rol: t.rol,
    texto: t.texto_anonimizado,
    paginas: t.paginas_recuperadas,
    creado: t.creado,
  }));
  const filasPrueba: FilaPrueba[] = (pruebas.data ?? []).map((p) => ({
    sesion_id: p.sesion_id,
    alumno: "yo",
    de_demo: false,
    estado: p.estado,
    actualizado: p.actualizado,
  }));
  const datos = armarPanel(filas, filasPrueba, { incluirDemo: true });
  const temas = datos.temas.filter((t) => t.tema.id !== SIN_TEMA.id);
  const conPractica = temas.filter((t) => t.respuestas > 0).sort((a, b) => (a.tasa ?? 1) - (b.tasa ?? 1));
  const porReforzar = conPractica.filter((t) => t.tasa !== null && t.respuestas >= 2 && t.tasa < 0.7);
  const sinPracticar = temas.filter((t) => t.respuestas === 0 && t.preguntas >= 2).slice(0, 3);
  const fallos = conPractica.flatMap((t) => t.fallos.map((f) => ({ ...f, tema: t.tema })));
  const confirmados = errores.data ?? [];

  return (
    <main className="min-h-dvh bg-[#f5f8ff] text-[#00286b] dark:bg-[#0b1530] dark:text-zinc-100" style={{ fontFamily: "var(--font-body)" }}>
      <div className="mx-auto max-w-3xl space-y-6 px-5 py-8">
        <header className="flex items-center justify-between gap-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#0061ff] dark:text-[#67e7ff]" style={{ fontFamily: "var(--font-display)" }}>
              Pluma
            </p>
            <h1 className="text-2xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>Tu repaso</h1>
            <p className="mt-1 text-sm text-[#44608f] dark:text-zinc-400">Lo que consultaste y practicaste con Pluma, y qué conviene repasar.</p>
          </div>
          <Link href="/#chat" className="shrink-0 rounded-full bg-[#0061ff] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0050d4]">
            Volver al chat
          </Link>
        </header>

        {temas.length === 0 && filasPrueba.length === 0 ? (
          <Tarjeta titulo="Todavía no hay nada que repasar">
            <p className="text-sm leading-6">Cuando hagas preguntas o prácticas en el chat, aquí verás tus temas y tus errores.</p>
          </Tarjeta>
        ) : (
          <>
            {(porReforzar.length > 0 || sinPracticar.length > 0) && (
              <Tarjeta titulo="Para practicar ahora">
                <ul className="space-y-3">
                  {porReforzar.map((fila) => (
                    <Sugerencia key={fila.tema.id} tema={fila.tema.nombre} temaId={fila.tema.id}
                      motivo={`Acertaste el ${pct(fila.tasa ?? 0)} en tus prácticas (${fila.aciertos} de ${fila.respuestas}). Repasa ${paginasDeTema(fila.tema)} del manual.`} />
                  ))}
                  {sinPracticar.map((fila) => (
                    <Sugerencia key={fila.tema.id} tema={fila.tema.nombre} temaId={fila.tema.id}
                      motivo={`Lo consultaste ${fila.preguntas} veces pero aún no lo practicaste.`} />
                  ))}
                </ul>
              </Tarjeta>
            )}

            {conPractica.length > 0 && (
              <Tarjeta titulo="Tus prácticas por tema">
                <ul className="space-y-3">
                  {conPractica.map((fila) => (
                    <li key={fila.tema.id} className="text-sm">
                      <div className="flex justify-between gap-3">
                        <span className="font-semibold">{fila.tema.nombre}</span>
                        <span className="tabular-nums">{pct(fila.tasa ?? 0)} <span className="text-[#44608f] dark:text-zinc-400">({fila.aciertos} de {fila.respuestas})</span></span>
                      </div>
                      <div className="mt-1 h-2 rounded-full bg-[#eef3fc] dark:bg-white/10">
                        <div className="h-2 rounded-full bg-[#0061ff] dark:bg-[#67e7ff]" style={{ width: `${(fila.tasa ?? 0) * 100}%`, minWidth: fila.aciertos ? 4 : 0 }} />
                      </div>
                    </li>
                  ))}
                </ul>
              </Tarjeta>
            )}

            {fallos.length > 0 && (
              <Tarjeta titulo="Preguntas que fallaste">
                <ul className="space-y-3">
                  {fallos.slice(0, 10).map((fallo, i) => (
                    <li key={`${fallo.sesionId}-${i}`} className="rounded-2xl border border-[#d4e1f7] p-4 text-sm leading-6 dark:border-white/10">
                      <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#0061ff] dark:text-[#67e7ff]">{fallo.tema.nombre}</p>
                      <p className="mt-1">{fallo.enunciado}</p>
                      <p className="mt-2"><span className="text-[#44608f] dark:text-zinc-400">Tu respuesta:</span> {fallo.elegida}</p>
                      <p><span className="text-[#44608f] dark:text-zinc-400">Correcta:</span> <span className="font-semibold">{fallo.correcta}</span></p>
                      {fallo.porQue && <p className="mt-1 text-[#44608f] dark:text-zinc-400">{fallo.porQue}</p>}
                    </li>
                  ))}
                </ul>
              </Tarjeta>
            )}

            {confirmados.length > 0 && (
              <Tarjeta titulo="Errores que revisó tu docente">
                <ul className="space-y-3">
                  {confirmados.slice(0, 10).map((error) => (
                    <li key={error.turno_id} className="text-sm leading-6">
                      <p className="font-semibold">{error.tipo_error}{error.detalle ? ` · ${error.detalle}` : ""}</p>
                      <p className="text-[#44608f] dark:text-zinc-400">«{error.texto.length > 180 ? `${error.texto.slice(0, 179)}…` : error.texto}»</p>
                    </li>
                  ))}
                </ul>
              </Tarjeta>
            )}

            {temas.length > 0 && (
              <Tarjeta titulo="Temas que consultaste">
                <ul className="flex flex-wrap gap-2">
                  {temas.filter((t) => t.preguntas > 0).map((fila) => (
                    <li key={fila.tema.id} className="rounded-full border border-[#d4e1f7] px-3 py-1 text-sm dark:border-white/10">
                      {fila.tema.nombre} <span className="tabular-nums text-[#44608f] dark:text-zinc-400">· {fila.preguntas}</span>
                    </li>
                  ))}
                </ul>
              </Tarjeta>
            )}
          </>
        )}
      </div>
    </main>
  );
}

function Tarjeta({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6 dark:border-white/10 dark:bg-white/5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff] dark:text-[#67e7ff]" style={{ fontFamily: "var(--font-display)" }}>
        {titulo}
      </h2>
      {children}
    </section>
  );
}

function Sugerencia({ tema, temaId, motivo }: { tema: string; temaId: string; motivo: string }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#f5f8ff] px-4 py-3 dark:bg-white/5">
      <div className="min-w-0">
        <p className="font-semibold">{tema}</p>
        <p className="text-sm text-[#44608f] dark:text-zinc-400">{motivo}</p>
      </div>
      <div className="flex shrink-0 gap-2">
        <Link href={pasoAPaso(temaId)} className="rounded-full bg-[#0061ff] px-4 py-1.5 text-sm font-semibold text-white hover:bg-[#0050d4] dark:bg-[#67e7ff] dark:text-[#00286b]">
          Paso a paso
        </Link>
        <Link href={practicar(tema)} className="rounded-full border border-[#0061ff] px-4 py-1.5 text-sm font-semibold text-[#0061ff] hover:bg-[#0061ff] hover:text-white dark:border-[#67e7ff] dark:text-[#67e7ff]">
          Quiz
        </Link>
      </div>
    </li>
  );
}
