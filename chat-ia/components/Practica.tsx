"use client";

import { Fragment, useCallback, useEffect, useRef, useState, type Ref } from "react";
import { faltaAviso } from "@/lib/aviso-cliente";
import { paginaImpresa, paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { TEMAS, type Tema } from "@/lib/temas";
import { gruposDeTemas } from "@/lib/temas-vistos";
import type { Accion, Ayuda, Vista } from "@/lib/practica";
import { pedirConEspera, textoEspera } from "@/lib/semaforo-cliente";
import "./practica.css";

const ESCALERA = ["Una pregunta", "Más directa", "Completa la frase", "La respuesta"];
const FASE: Record<Vista["fase"], string> = {
  principal: "Pregunta",
  comprobacion: "Otro parecido",
  cierre: "Tu cierre",
  fin: "Terminaste",
};
const ESTADO_IDEA: Record<string, string> = {
  construida: "Construida",
  comprobada: "Comprobada",
  con_material: "Con la respuesta",
  para_repasar: "Para repasar",
};

export function SelectorTema({ fecha, onElegir, onCerrar }: {
  fecha?: string;
  onElegir: (tema: Tema) => void;
  onCerrar: () => void;
}) {
  const bloques = [...new Set(TEMAS.map((t) => t.bloque))];
  return (
    <section className="practica" aria-labelledby="practica-elegir">
      <header className="practica-cab">
        <div>
          <p className="practica-kicker">Paso a paso</p>
          <h2 id="practica-elegir" tabIndex={-1}>¿Qué tema quieres practicar?</h2>
          <p className="practica-sub">EDÜKA te hace preguntas y te da ayuda solo cuando la necesitas. Al final, lo explicas tú.</p>
        </div>
        <button type="button" className="practica-btn" onClick={onCerrar}>Volver al chat</button>
      </header>
      {gruposDeTemas(fecha).map(({ titulo, temas }) => {
        const Subtitulo = titulo ? "h4" : "h3";
        return (
          <Fragment key={titulo ?? "todos"}>
            {titulo && <h3 className="practica-grupo">{titulo}</h3>}
            {bloques.filter((bloque) => temas.some((t) => t.bloque === bloque)).map((bloque) => (
              <div key={bloque} className="practica-bloque">
                <Subtitulo>{bloque}</Subtitulo>
                <div className="practica-temas">
                  {temas.filter((t) => t.bloque === bloque).map((tema) => (
                    <button key={tema.id} type="button" onClick={() => onElegir(tema)}>{tema.nombre}</button>
                  ))}
                </div>
              </div>
            ))}
          </Fragment>
        );
      })}
    </section>
  );
}

export default function Practica({ tema, onSalir, onOtro, onQuiz, onContexto }: {
  tema: Tema;
  onSalir: () => void;
  onOtro: () => void;
  onQuiz: (pedido: string) => void;
  onContexto?: (ctx: { practicaId?: string }) => void;
}) {
  const [vista, setVista] = useState<Vista | null>(null);
  const intento = useRef<{ practicaId: string; version: number } | null>(null);
  const pendiente = useRef<{ gesto: string; operacion: string } | null>(null);
  const bloqueo = useRef(false);
  const [texto, setTexto] = useState("");
  // La respuesta que EDÜKA acaba de evaluar: se lee junto al comentario.
  const [evaluada, setEvaluada] = useState<string | null>(null);
  // Cambia con cada vista: un comentario igual al anterior también se anuncia y corre su foco/desplazamiento.
  const [vuelta, setVuelta] = useState<{ n: number; paso: "pregunta" | Accion | null }>({ n: 0, paso: null });
  const anterior = useRef<Vista | null>(null);
  const [cargando, setCargando] = useState<Accion | null>("iniciar");
  const [error, setError] = useState<string | null>(null);
  // Puesto en la cola cuando el servidor está lleno (null: no espera).
  const [puesto, setPuesto] = useState<number | null>(null);
  const [conflicto, setConflicto] = useState(false);
  const pregunta = useRef<HTMLHeadingElement>(null);
  const caja = useRef<HTMLTextAreaElement>(null);
  const ayudaRef = useRef<HTMLDivElement>(null);
  const mensajesRef = useRef<HTMLDivElement>(null);
  const iniciado = useRef(false);
  // Al volver a entrar con una práctica a medias: «Continuar» o «Empezar otra» (TASK-61).
  const [aMedias, setAMedias] = useState(false);

  const enviar = useCallback(async (accion: Accion, extra: { texto?: string; opcion?: number } = {}) => {
    if (bloqueo.current) return;
    bloqueo.current = true;
    setCargando(accion);
    setError(null);
    try {
      async function pedir(cuerpo: Record<string, unknown>) {
        const res = await pedirConEspera("/api/practica", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ temaId: tema.id, ...cuerpo }),
        }, setPuesto);
        if (await faltaAviso(res)) return null;
        const data = await res.json().catch(() => ({}));
        if (res.status === 409) setConflicto(true);
        if (!res.ok) throw new Error(data.error || "EDÜKA no pudo responder. Inténtalo otra vez.");
        return data;
      }
      let data;
      if (accion === "abrir") {
        const reabre = Boolean(intento.current?.practicaId);
        data = await pedir({ accion, practicaId: intento.current?.practicaId });
        if (data && data.practicaId === null) data = await pedir({ accion: "iniciar" });
        else if (data?.vista && !reabre && data.vista.fase !== "fin") setAMedias(true);
      } else if (accion === "iniciar") {
        data = await pedir({ accion });
        setAMedias(false);
      } else {
        const gesto = JSON.stringify({ accion, ...extra });
        if (pendiente.current?.gesto !== gesto) pendiente.current = { gesto, operacion: crypto.randomUUID() };
        data = await pedir({ accion, ...intento.current, ...extra, operacion: pendiente.current.operacion });
      }
      if (!data) return;
      if (!data.vista) throw new Error("EDÜKA no pudo responder. Inténtalo otra vez.");
      intento.current = { practicaId: data.practicaId, version: data.version };
      onContexto?.({ practicaId: data.practicaId });
      pendiente.current = null;
      setConflicto(false);
      const previa = anterior.current;
      anterior.current = data.vista;
      const cambioPregunta = previa?.pregunta !== data.vista.pregunta;
      if (cambioPregunta) {
        // Lo escrito se conserva para corregirlo; la caja se vacía solo al cambiar de pregunta.
        setTexto("");
      }
      setVista(data.vista);
      setVuelta((v) => ({ n: v.n + 1, paso: cambioPregunta ? "pregunta" : accion !== "abrir" ? accion : null }));
      setEvaluada(accion === "responder" ? extra.texto ?? null : null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "EDÜKA no pudo responder.");
    } finally {
      bloqueo.current = false;
      setCargando(null);
    }
  }, [onContexto, tema.id]);

  useEffect(() => () => { onContexto?.({}); }, [onContexto]);

  useEffect(() => {
    const paso = vuelta.paso;
    if (!paso) return;
    if (paso === "pregunta") {
      pregunta.current?.focus();
      return;
    }
    // E5: el comentario o la ayuda recién abierta se muestra donde el alumno está mirando.
    const destino = (paso === "ayuda" ? ayudaRef.current : null) ?? mensajesRef.current;
    destino?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    // Al responder no se enfoca: aria-live ya lo anuncia y el foco sigue en la caja para corregir. Si la caja
    // se fue porque el ejercicio terminó, el foco va a la pregunta y no se pierde.
    const foco = paso !== "responder" ? destino : caja.current ? null : pregunta.current;
    foco?.focus({ preventScroll: true });
  }, [vuelta]);

  useEffect(() => {
    if (iniciado.current) return;
    iniciado.current = true;
    void enviar("abrir");
  }, [enviar]);

  const ocupado = cargando !== null;
  const puede = (accion: string) => Boolean(vista?.acciones.includes(accion)) && !ocupado && !conflicto;
  const responder = () => {
    if (!puede("responder")) return;
    void enviar("responder", { texto });
  };

  if (!vista) {
    return (
      <section className="practica" aria-labelledby="practica-pregunta" aria-busy={ocupado}>
        <header className="practica-cab">
          <div>
            <p className="practica-kicker">Paso a paso · {tema.nombre}</p>
            <h2 id="practica-pregunta" tabIndex={-1}>{error ? "No se pudo empezar" : "Preparando tu práctica…"}</h2>
            <p className="practica-sub" role={error ? "alert" : "status"}>
              {error ?? (puesto !== null ? textoEspera(puesto) : "EDÜKA arma las preguntas con el material del curso. La primera vez en un tema puede tardar hasta un minuto.")}
            </p>
          </div>
          <button type="button" className="practica-btn" onClick={onSalir}>Volver al chat</button>
        </header>
        {error && <button type="button" className="practica-btn principal" disabled={ocupado} aria-busy={ocupado}
          onClick={() => void enviar("abrir")}>Reintentar</button>}
      </section>
    );
  }

  const fin = vista.fase === "fin";
  if (aMedias) {
    return (
      <section className="practica" aria-labelledby="practica-pregunta">
        <header className="practica-cab">
          <div>
            <p className="practica-kicker">Paso a paso · {vista.tema}</p>
            <h2 id="practica-pregunta" tabIndex={-1}>Tienes una práctica a medias</h2>
            <p className="practica-sub">Vas en el caso {vista.caso} de {vista.total}. Puedes seguir donde quedaste o empezar con otros ejercicios.</p>
          </div>
          <button type="button" className="practica-btn" onClick={onSalir}>Volver al chat</button>
        </header>
        {puesto !== null && <p role="status" className="practica-msg info">{textoEspera(puesto)}</p>}
        <div className="practica-acciones">
          <button type="button" className="practica-btn principal" disabled={ocupado} onClick={() => setAMedias(false)}>Continuar</button>
          <button type="button" className="practica-btn" disabled={ocupado} aria-busy={cargando === "iniciar"}
            onClick={() => void enviar("iniciar")}>Empezar otra</button>
        </div>
      </section>
    );
  }
  return (
    <section className="practica" aria-labelledby="practica-pregunta">
      <header className="practica-cab">
        <div>
          <p className="practica-kicker">Paso a paso · {vista.tema}</p>
          {!fin && (
            <div className="practica-progreso" aria-label={`Caso ${vista.caso} de ${vista.total}`}>
              {Array.from({ length: vista.total }, (_, i) => (
                <span key={i} data-hecho={i + 1 < vista.caso || vista.fase === "cierre" ? "" : undefined}
                  data-actual={i + 1 === vista.caso && vista.fase !== "cierre" ? "" : undefined} />
              ))}
              <small>{vista.fase === "cierre" ? "Cierre" : `Caso ${vista.caso} de ${vista.total}`}</small>
            </div>
          )}
        </div>
        <button type="button" className="practica-btn" onClick={onSalir}>Volver al chat</button>
      </header>

      <article className="practica-tarjeta">
        <p className="practica-fase">{FASE[vista.fase]}</p>
        {fin ? (
          <h2 id="practica-pregunta" ref={pregunta} tabIndex={-1}>¡Práctica terminada!</h2>
        ) : (
          <>
            <h2 id="practica-pregunta" ref={pregunta} tabIndex={-1}>{vista.pregunta}</h2>
            {vista.alt && <p className="practica-alt">Dicho de otra forma: {vista.alt}</p>}
          </>
        )}

        <div aria-live="polite" className="practica-mensajes" ref={mensajesRef} tabIndex={-1}>
          {evaluada && <p className="practica-evaluada"><strong>Tu respuesta:</strong> {evaluada}</p>}
          {vista.mensajes.map((m, i) => (
            <p key={`${vuelta.n}-${i}`} className={`practica-msg ${m.tipo}`}>{paginasImpresasEnTexto(m.texto)}</p>
          ))}
          {vista.cita && (() => {
            const pag = paginaImpresa(vista.cita.pagina);
            return (
              <blockquote className="practica-cita">
                «{vista.cita.texto}»<footer>Material del curso{pag !== null ? `, p. ${pag}` : ""}</footer>
              </blockquote>
            );
          })()}
        </div>

        {!fin && vista.fase !== "cierre" && (() => {
          const mostrarEscalera = vista.acciones.includes("responder");
          const mostrarAyuda = Boolean(vista.ayuda && !yaDicha(vista) && (mostrarEscalera || vista.ayuda.tipo === "respuesta"));
          if (!mostrarEscalera && !mostrarAyuda) return null;
          const actual = vista.nivel ?? 0;
          return (
            <div className="practica-ayuda" role="region" aria-label="Ayuda">
              {mostrarEscalera && (
                <div className="practica-escalera-bloque">
                  <div className="practica-ayuda-cab">
                    <span className="practica-ayuda-titulo">Camino de pistas</span>
                    <span className="practica-ayuda-cuenta" data-activo={actual > 0 ? "" : undefined}>
                      {actual > 0 ? `Paso ${actual} de ${ESCALERA.length}` : "Sin pistas aún"}
                    </span>
                  </div>
                  <ol className="practica-escalera" aria-label={`Ayuda ${actual} de ${ESCALERA.length}`}>
                    {ESCALERA.map((nombre, i) => {
                      const nivel = i + 1;
                      const disponible = Boolean(vista.niveles?.includes(nivel));
                      const estado = !disponible
                        ? "fuera"
                        : nivel === actual
                          ? "actual"
                          : nivel < actual
                            ? "hecho"
                            : "pendiente";
                      return (
                        <li
                          key={nombre}
                          className="practica-paso"
                          data-estado={estado}
                          data-activo={actual >= nivel && disponible ? "" : undefined}
                          data-fuera={disponible ? undefined : ""}
                          data-alcanzado={actual >= nivel ? "" : undefined}
                          data-superado={actual > nivel ? "" : undefined}
                          aria-current={estado === "actual" ? "step" : undefined}
                        >
                          <span className="practica-paso-nodo" aria-hidden="true">
                            {estado === "hecho" ? (
                              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M3.5 8.5 6.5 11.5 12.5 5" />
                              </svg>
                            ) : (
                              nivel
                            )}
                          </span>
                          <span className="practica-paso-texto">{nombre}</span>
                          {estado === "hecho" && <span className="sr-only"> (completado)</span>}
                          {estado === "fuera" && <span className="sr-only"> (no disponible)</span>}
                        </li>
                      );
                    })}
                  </ol>
                </div>
              )}
              {mostrarAyuda && vista.ayuda && (
                <CajaAyuda ref={ayudaRef} ayuda={vista.ayuda} />
              )}
            </div>
          );
        })()}

        {!fin && vista.acciones.includes("responder") && (
          <>
            <label htmlFor="practica-texto" className="sr-only">Tu respuesta</label>
            <textarea id="practica-texto" ref={caja} value={texto} rows={3} maxLength={1500}
              onChange={(e) => setTexto(e.target.value)}
              onKeyDown={(e) => {
                // Como en el chat: en el teléfono Enter baja de línea y se envía con el botón.
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing
                  && !window.matchMedia?.("(pointer: coarse)").matches) {
                  e.preventDefault();
                  responder();
                }
              }}
              placeholder={vista.fase === "cierre"
                ? "Explícalo con tus palabras y escribe un ejemplo tuyo. Sin mirar el material."
                : vista.ayuda?.tipo === "respuesta"
                  ? "Explícala con una analogía o un ejemplo de tu vida diaria."
                  : "Escribe con tus palabras, aunque no estés seguro."} />
          </>
        )}

        {error && <p role="alert" className="practica-msg aviso">{error}</p>}
        {puesto !== null && <p role="status" className="practica-msg info">{textoEspera(puesto)}</p>}
        {conflicto && <button type="button" className="practica-btn" disabled={ocupado}
          onClick={() => void enviar("abrir")}>Volver a abrir</button>}

        <div className="practica-acciones">
          {puede("siguiente") || (vista.acciones.includes("siguiente") && ocupado) ? (
            <>
              <button type="button" className="practica-btn principal" disabled={ocupado}
                aria-busy={cargando === "siguiente"} onClick={() => void enviar("siguiente")}>
                {cargando === "siguiente"
                  ? "…"
                  : vista.fase === "cierre"
                    ? "Terminar práctica"
                    : vista.caso >= vista.total
                      ? "Ir al cierre"
                      : "Siguiente ejercicio"}
              </button>
              {vista.acciones.includes("parecido") && (
                <button type="button" className="practica-btn" disabled={ocupado} aria-busy={cargando === "parecido"}
                  onClick={() => void enviar("parecido")}>{cargando === "parecido" ? "…" : "Probar otro parecido"}</button>
              )}
              <button type="button" className="practica-btn" onClick={onSalir}>Volver al chat</button>
            </>
          ) : !fin && (
            <>
              <button type="button" className="practica-btn principal" disabled={!puede("responder") || !texto.trim()}
                aria-busy={cargando === "responder"} onClick={responder}>
                {cargando === "responder" ? "Revisando…" : "Responder"}
              </button>
              {vista.acciones.includes("ayuda") && (
                <button type="button" className="practica-btn" disabled={!puede("ayuda")} aria-busy={cargando === "ayuda"} onClick={() => void enviar("ayuda")}>Pedir ayuda</button>
              )}
              {vista.acciones.includes("no_se") && (
                <button type="button" className="practica-btn" disabled={!puede("no_se")} aria-busy={cargando === "no_se"} onClick={() => void enviar("no_se")}>No sé</button>
              )}
              {vista.acciones.includes("saltar") && (
                <button type="button" className="practica-btn" disabled={!puede("saltar")} aria-busy={cargando === "saltar"}
                  onClick={() => void enviar("saltar")}>Saltar este ejercicio</button>
              )}
              {vista.acciones.includes("repasar") && (
                <button type="button" className="practica-btn" disabled={!puede("repasar")} aria-busy={cargando === "repasar"} onClick={() => void enviar("repasar")}>
                  {vista.fase === "cierre" ? "Terminar" : "Seguir y repasar después"}
                </button>
              )}
            </>
          )}
          {fin && (
            <>
              <button type="button" className="practica-btn principal" onClick={onOtro}>Practicar otro tema</button>
              {tema.id !== "lecturas" && <button type="button" className="practica-btn"
                onClick={() => onQuiz(tema.id)}>Quiz del mismo tema</button>}
              <button type="button" className="practica-btn" onClick={onSalir}>Volver al chat</button>
            </>
          )}
        </div>
      </article>

      {fin && vista.repasar && vista.repasar.length > 0 && (
        <section className="practica-construido">
          <h3>Para repasar</h3>
          <ul>{vista.repasar.map((r, i) => <li key={i}>{paginasImpresasEnTexto(r.texto)}</li>)}</ul>
        </section>
      )}

      {vista.ideas.length > 0 && (
        <section className="practica-construido">
          <h3>Lo que ya construiste</h3>
          <ul>
            {vista.ideas.map((idea, i) => (
              <li key={i}>
                <span className="practica-etiqueta" data-estado={idea.estado}>{ESTADO_IDEA[idea.estado] ?? idea.estado}</span>
                {idea.texto || "—"}
              </li>
            ))}
          </ul>
        </section>
      )}
    </section>
  );
}

// La pista de nivel 1 ya viene en el mensaje de la tarjeta: no se repite en la caja.
function yaDicha(vista: Vista): boolean {
  const ayuda = vista.ayuda;
  return ayuda?.tipo === "pista" && vista.mensajes.some((m) => m.texto.includes(ayuda.texto));
}

function CajaAyuda({ ayuda, ref }: { ayuda: Ayuda; ref?: Ref<HTMLDivElement> }) {
  if (ayuda.tipo === "pista") {
    return <div className="practica-caja" ref={ref} tabIndex={-1}><p><strong>{ESCALERA[ayuda.nivel - 1]}:</strong> {paginasImpresasEnTexto(ayuda.texto)}</p></div>;
  }
  if (ayuda.tipo === "hueco") {
    return <div className="practica-caja" ref={ref} tabIndex={-1}><p><strong>Completa la frase:</strong> {paginasImpresasEnTexto(ayuda.texto)}</p></div>;
  }
  const pag = paginaImpresa(ayuda.pagina);
  return (
    <div className="practica-caja" ref={ref} tabIndex={-1}>
      <blockquote className="practica-cita">
        «{paginasImpresasEnTexto(ayuda.texto)}»<footer>La respuesta{pag !== null ? `, p. ${pag}` : ""}</footer>
      </blockquote>
      <p>Ahora explícamela con una analogía o un ejemplo tuyo.</p>
    </div>
  );
}
