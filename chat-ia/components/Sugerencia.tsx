"use client";

import { useCallback, useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { faltaAviso } from "@/lib/aviso-cliente";
import { MAX_SUGERENCIA, type ContextoSugerencia } from "@/lib/sugerencias";
import "./sugerencia.css";

const ENFOCABLES = 'button:not(:disabled), textarea:not(:disabled), input:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])';

function moverFocoConTab(
  evento: { shiftKey: boolean; preventDefault: () => void },
  raiz: HTMLElement,
) {
  evento.preventDefault();
  const enfocables = [...raiz.querySelectorAll<HTMLElement>(ENFOCABLES)];
  if (!enfocables.length) return;
  const actual = document.activeElement instanceof HTMLElement
    ? enfocables.indexOf(document.activeElement)
    : -1;
  const siguiente = actual === -1
    ? (evento.shiftKey ? enfocables.length - 1 : 0)
    : (actual + (evento.shiftKey ? -1 : 1) + enfocables.length) % enfocables.length;
  enfocables[siguiente].focus();
}

function esErrorNombre(valor: unknown, nombre: string): boolean {
  return typeof valor === "object" && valor !== null && "name" in valor && valor.name === nombre;
}

export interface PropsBotonSugerencia {
  contexto: ContextoSugerencia;
  variante?: "cabecera" | "secundario" | "repaso";
  etiqueta?: string;
  borrador?: string;
  solicitudId?: string | null;
  onBorrador?: (texto: string, solicitudId: string | null) => void;
}

function IconoSugerencia() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      <path d="M12 8v4" />
      <path d="M12 15h.01" />
    </svg>
  );
}

function IconoCerrar() {
  return (
    <svg viewBox="0 0 24 24" width={20} height={20} fill="none" stroke="currentColor" strokeWidth={2}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M18 6L6 18M6 6l12 12" />
    </svg>
  );
}

function IconoListo() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 6L9 17l-5-5" />
    </svg>
  );
}

function descripcionDeContexto(contexto: ContextoSugerencia): string {
  if (contexto.preguntaId) {
    return "Cuéntanos qué ves mal en esta pregunta. Se enviará junto con la referencia de la pregunta, sin datos personales.";
  }
  if (contexto.turnoId) {
    return "Cuéntanos qué falló o qué mejorarías. Se enviará junto con tu último mensaje, sin incluir datos personales.";
  }
  return "Cuéntanos qué falló o qué mejorarías. No incluyas datos personales.";
}

export function BotonSugerencia({
  contexto,
  variante = "cabecera",
  etiqueta = "Sugerencias",
  borrador,
  solicitudId: solicitudIdExterna,
  onBorrador,
}: PropsBotonSugerencia) {
  const [abierta, setAbierta] = useState(false);
  const [textoInterno, setTextoInterno] = useState("");
  const [contextoBorrador, setContextoBorrador] = useState<ContextoSugerencia | null>(null);
  const [sinReferencia, setSinReferencia] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [focoFallo, setFocoFallo] = useState(0);
  const [enviada, setEnviada] = useState(false);

  const botonRef = useRef<HTMLButtonElement>(null);
  const dialogoRef = useRef<HTMLDivElement>(null);
  const campoRef = useRef<HTMLTextAreaElement>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const enviarRef = useRef<HTMLButtonElement>(null);
  const cerrarExitoRef = useRef<HTMLButtonElement>(null);
  const enviandoRef = useRef(false);
  const montadoRef = useRef(true);
  const solicitudIdRef = useRef<string | null>(solicitudIdExterna ?? null);
  if (solicitudIdExterna !== undefined) solicitudIdRef.current = solicitudIdExterna;

  const texto = borrador ?? textoInterno;
  const fijarTexto = (valor: string, id: string | null = null) => {
    solicitudIdRef.current = id;
    if (onBorrador) onBorrador(valor, id);
    else setTextoInterno(valor);
  };
  const contextoActivo = contextoBorrador ?? contexto;
  const contextoVisible: ContextoSugerencia = sinReferencia
    ? { pantalla: contextoActivo.pantalla, ...(contextoActivo.tema ? { tema: contextoActivo.tema } : {}) }
    : contextoActivo;

  const tituloId = useId();
  const descId = useId();
  const campoId = useId();

  useEffect(() => {
    montadoRef.current = true;
    return () => { montadoRef.current = false; };
  }, []);

  const cerrar = useCallback(() => {
    if (enviandoRef.current) return;
    setAbierta(false);
    setEnviada(false);
    setError(null);
    botonRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!abierta) return;
    if (enviada) cerrarExitoRef.current?.focus();
    else campoRef.current?.focus();
  }, [abierta, enviada]);

  useEffect(() => {
    if (!abierta || enviando || !error) return;
    if (focoFallo) {
      if (enviarRef.current && !enviarRef.current.disabled) {
        enviarRef.current.focus({ preventScroll: true });
      } else {
        campoRef.current?.focus({ preventScroll: true });
      }
    }
    errorRef.current?.scrollIntoView?.({ block: "nearest" });
  }, [focoFallo, abierta, enviando, error]);

  useEffect(() => {
    if (!abierta) return;
    const alTecla = (evento: globalThis.KeyboardEvent) => {
      if (evento.defaultPrevented || dialogoRef.current?.contains(evento.target as Node)) return;
      if (evento.key === "Escape") {
        evento.preventDefault();
        cerrar();
        return;
      }
      if (evento.key !== "Tab" || evento.altKey || evento.ctrlKey || evento.metaKey) return;
      const raiz = dialogoRef.current;
      if (!raiz) return;
      moverFocoConTab(evento, raiz);
    };
    document.addEventListener("keydown", alTecla);
    return () => document.removeEventListener("keydown", alTecla);
  }, [abierta, cerrar]);

  const manejarTecla = (evento: KeyboardEvent<HTMLDivElement>) => {
    if (evento.key === "Escape") {
      evento.preventDefault();
      evento.stopPropagation();
      cerrar();
      return;
    }
    if (evento.key !== "Tab" || evento.altKey || evento.ctrlKey || evento.metaKey) return;
    const raiz = dialogoRef.current;
    if (!raiz) return;
    // Mueve el foco por código en todos los pasos para que Safari no saque Tab del diálogo.
    evento.stopPropagation();
    moverFocoConTab(evento, raiz);
  };

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    if (enviandoRef.current) return;
    if (!texto.trim()) {
      setError("Escribe tu sugerencia antes de enviar.");
      campoRef.current?.focus();
      return;
    }
    if (texto.length > MAX_SUGERENCIA) {
      setError(`Tu sugerencia puede tener hasta ${MAX_SUGERENCIA} caracteres.`);
      return;
    }

    enviandoRef.current = true;
    setEnviando(true);
    setError(null);
    const solicitudId = solicitudIdRef.current ?? crypto.randomUUID();
    solicitudIdRef.current = solicitudId;
    onBorrador?.(texto, solicitudId);

    const cuerpo = sinReferencia
      ? {
          pantalla: contextoActivo.pantalla,
          texto,
          solicitudId,
          ...(contextoActivo.tema ? { tema: contextoActivo.tema } : {}),
        }
      : {
          pantalla: contextoActivo.pantalla,
          texto,
          solicitudId,
          ...(contextoActivo.turnoId ? { turnoId: contextoActivo.turnoId } : {}),
          ...(contextoActivo.quizId ? { quizId: contextoActivo.quizId } : {}),
          ...(contextoActivo.preguntaId ? { preguntaId: contextoActivo.preguntaId } : {}),
          ...(contextoActivo.practicaId ? { practicaId: contextoActivo.practicaId } : {}),
          ...(contextoActivo.tema ? { tema: contextoActivo.tema } : {}),
        };

    const senal = AbortSignal.timeout(15_000);
    try {
      const res = await fetch("/api/sugerencias", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: senal,
        body: JSON.stringify(cuerpo),
      });
      if (await faltaAviso(res)) return;
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        const mensaje = data && typeof data === "object" && "error" in data && typeof data.error === "string"
          ? data.error
          : "No se pudo enviar tu sugerencia. Inténtalo otra vez.";
        const puedeSinReferencia = Boolean(
          data && typeof data === "object" && "sinReferencia" in data && data.sinReferencia === true,
        );
        if (montadoRef.current) {
          if (puedeSinReferencia) {
            solicitudIdRef.current = null;
            onBorrador?.(texto, null);
            setSinReferencia(true);
          }
          setError(mensaje);
          setFocoFallo((n) => n + 1);
        }
        return;
      }
      solicitudIdRef.current = null;
      // Vacío con id: limpia solo si el borrador sigue siendo el de este envío.
      onBorrador?.("", solicitudId);
      if (!montadoRef.current) return;
      if (!onBorrador) setTextoInterno("");
      setContextoBorrador(null);
      setSinReferencia(false);
      setError(null);
      setEnviada(true);
    } catch (err) {
      if (montadoRef.current) {
        // En Safari el timeout de fetch llega como AbortError con TimeoutError en signal.reason.
        const vencio = esErrorNombre(err, "TimeoutError")
          || (esErrorNombre(err, "AbortError") && esErrorNombre(senal.reason, "TimeoutError"));
        setError(vencio
          ? "Tardó demasiado en responder. Inténtalo otra vez."
          : "No se pudo enviar tu sugerencia. Revisa tu conexión e inténtalo otra vez.");
        setFocoFallo((n) => n + 1);
      }
    } finally {
      enviandoRef.current = false;
      if (montadoRef.current) setEnviando(false);
    }
  };

  const claseBoton = [
    variante === "cabecera" ? "pluma-exit sugerencia-trigger sugerencia-trigger-cabecera" : "",
    variante === "repaso" ? "sugerencia-trigger sugerencia-trigger-repaso" : "",
    variante === "secundario" ? "practica-btn sugerencia-trigger sugerencia-trigger-secundario" : "",
  ].filter(Boolean).join(" ");

  const titulo = contextoVisible.preguntaId ? "Reportar esta pregunta" : "Enviar una sugerencia";

  return (
    <>
      <button
        ref={botonRef}
        type="button"
        className={claseBoton}
        aria-haspopup="dialog"
        aria-expanded={abierta}
        title={etiqueta === "Sugerencias" ? "Enviar una sugerencia o reportar un problema" : etiqueta}
        onClick={() => {
          setEnviada(false);
          setError(null);
          setContextoBorrador((prev) => (texto.trim() && prev ? prev : { ...contexto }));
          if (!texto.trim()) setSinReferencia(false);
          setAbierta(true);
        }}
      >
        <IconoSugerencia />
        <span className="sugerencia-etiqueta">{etiqueta}</span>
      </button>

      {abierta && typeof document !== "undefined" && createPortal(
        <div
          className="sugerencia-fondo"
          onClick={(evento) => {
            if (evento.target === evento.currentTarget) cerrar();
          }}
        >
          <div
            ref={dialogoRef}
            className="sugerencia-dialogo"
            role="dialog"
            aria-modal="true"
            aria-labelledby={tituloId}
            aria-describedby={descId}
            onKeyDown={manejarTecla}
          >
            <div className="sugerencia-cabecera">
              <h2 id={tituloId} className="sugerencia-titulo">{titulo}</h2>
              <button
                type="button"
                className="sugerencia-cerrar"
                aria-label="Cerrar"
                disabled={enviando}
                onClick={cerrar}
              >
                <IconoCerrar />
              </button>
            </div>

            {enviada ? (
              <div className="sugerencia-exito">
                <div className="sugerencia-exito-marca" role="status">
                  <IconoListo />
                  <span>¡Gracias! Guardamos tu sugerencia.</span>
                </div>
                <p id={descId}>El equipo de EDÜKA la revisará para seguir mejorando la herramienta.</p>
                <div className="sugerencia-acciones">
                  <button
                    type="button"
                    className="sugerencia-btn"
                    onClick={() => {
                      setEnviada(false);
                      setError(null);
                      setSinReferencia(false);
                      setContextoBorrador({ ...contexto });
                    }}
                  >
                    Enviar otra
                  </button>
                  <button
                    ref={cerrarExitoRef}
                    type="button"
                    className="sugerencia-btn principal"
                    onClick={cerrar}
                  >
                    Cerrar
                  </button>
                </div>
              </div>
            ) : (
              <form className="sugerencia-form" onSubmit={enviar} noValidate>
                <div className="sugerencia-cuerpo">
                  <p id={descId} className="sugerencia-desc">{descripcionDeContexto(contextoVisible)}</p>
                  <div className="sugerencia-campo-cab">
                    <label htmlFor={campoId} className="sugerencia-label">Tu sugerencia</label>
                    <span className="sugerencia-cuenta">{texto.length} / {MAX_SUGERENCIA}</span>
                  </div>
                  <textarea
                    ref={campoRef}
                    id={campoId}
                    className="sugerencia-textarea"
                    rows={4}
                    maxLength={MAX_SUGERENCIA}
                    readOnly={enviando}
                    value={texto}
                    placeholder={contextoVisible.preguntaId
                      ? "Por ejemplo: la respuesta marcada como correcta no coincide con el manual…"
                      : "Por ejemplo: la explicación no quedó clara o un botón no respondió…"}
                    onChange={(evento) => {
                      const siguiente = evento.target.value;
                      fijarTexto(siguiente);
                      if (!siguiente.trim()) {
                        setContextoBorrador(null);
                        setSinReferencia(false);
                      } else if (!contextoBorrador) {
                        setContextoBorrador({ ...contexto });
                      }
                      if (error) setError(null);
                    }}
                  />
                  {error && <p ref={errorRef} role="alert" className="sugerencia-error">{error}</p>}
                </div>
                <div className="sugerencia-acciones">
                  <button
                    type="button"
                    className="sugerencia-btn"
                    disabled={enviando}
                    onClick={cerrar}
                  >
                    Cancelar
                  </button>
                  <button
                    ref={enviarRef}
                    type="submit"
                    className="sugerencia-btn principal"
                    disabled={enviando || !texto.trim()}
                    aria-busy={enviando}
                  >
                    {enviando
                      ? "Enviando…"
                      : sinReferencia
                        ? "Enviar sin referencia"
                        : error
                          ? "Reintentar"
                          : "Enviar"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}
