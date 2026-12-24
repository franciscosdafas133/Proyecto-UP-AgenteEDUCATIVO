"use client";

import { useEffect, useId, useRef, useState, type ClipboardEvent, type DragEvent } from "react";
import {
  clasificarArchivo,
  etiquetaExtension,
  formatearTamano,
  validarArchivoCliente,
} from "@/lib/preparar-adjunto";
import { ClipIcon, CloseIcon, FileIcon, FileTextIcon, SendIcon, StopIcon } from "./icons";

interface Props {
  onSend: (text: string, archivo?: File) => void | boolean | string | Promise<boolean | string | void>;
  onStop: () => void;
  isStreaming: boolean;
  visible: boolean;
  /** True mientras se procesa el archivo (compresión de imagen, lectura de PDF, etc.). */
  preparando?: boolean;
  /** Incrementar (p. ej. al entrar desde /?foto) para enfocar y resaltar el botón adjuntar. */
  focoAdjuntar?: number;
  /** Texto que llega de un enlace (/?pedir=…): se deja escrito y el alumno decide si lo envía. */
  borrador?: { texto: string; id: number } | null;
  /** Avisa en cuanto el alumno empieza a escribir o toca adjuntar. */
  onActividad?: () => void;
  /** True mientras haya texto, adjunto o un envío en preparación. */
  onPendiente?: (hay: boolean) => void;
}

export default function Composer({
  onSend,
  onStop,
  isStreaming,
  visible,
  preparando = false,
  focoAdjuntar = 0,
  borrador = null,
  onActividad,
  onPendiente,
}: Props) {
  const [value, setValue] = useState("");
  const [adjunto, setAdjunto] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [aviso, setAviso] = useState("");
  const [arrastrando, setArrastrando] = useState(false);
  const [resaltado, setResaltado] = useState(false);
  const [enviando, setEnviando] = useState(false);

  const avisoId = useId();
  const ref = useRef<HTMLTextAreaElement>(null);
  const archivoRef = useRef<HTMLInputElement>(null);
  const adjuntarBtnRef = useRef<HTMLButtonElement>(null);
  const dragDepthRef = useRef(0);

  const ocupado = preparando || enviando;
  const tienePendiente = Boolean(value || adjunto || enviando);

  useEffect(() => {
    onPendiente?.(tienePendiente);
  }, [tienePendiente, onPendiente]);

  useEffect(() => () => onPendiente?.(false), [onPendiente]);

  // Autoajusta la altura del textarea
  useEffect(() => {
    const el = ref.current;
    if (!el || !visible) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value, visible]);

  // Miniatura efímera para imágenes adjuntas, siempre revocada al limpiar/cambiar.
  useEffect(() => {
    if (!adjunto || clasificarArchivo(adjunto) !== "imagen" || typeof URL.createObjectURL !== "function") {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(adjunto);
    setPreviewUrl(url);
    return () => {
      if (typeof URL.revokeObjectURL === "function") URL.revokeObjectURL(url);
    };
  }, [adjunto]);

  // Resalta y enfoca el botón adjuntar cuando se solicita (p. ej. redirección desde /foto).
  useEffect(() => {
    if (!focoAdjuntar) return;
    adjuntarBtnRef.current?.focus();
    setResaltado(true);
    const timer = setTimeout(() => setResaltado(false), 1800);
    return () => clearTimeout(timer);
  }, [focoAdjuntar]);

  useEffect(() => {
    if (!borrador) return;
    setValue(borrador.texto);
    setAviso("");
    ref.current?.focus();
  }, [borrador]);

  const elegirArchivo = (candidato: File | null | undefined) => {
    if (!candidato || ocupado || isStreaming) return;
    const error = validarArchivoCliente(candidato);
    if (error) {
      setAviso(error);
      return;
    }
    setAdjunto(candidato);
    setAviso("");
    onActividad?.();
    ref.current?.focus();
  };

  const quitarAdjunto = () => {
    if (ocupado) return;
    setAdjunto(null);
    setAviso("");
    ref.current?.focus();
  };

  const submit = async () => {
    if (isStreaming || ocupado) return;
    const text = value.trim();
    if (!adjunto && !text) return;

    const archivoActual = adjunto ?? undefined;
    if (!archivoActual) {
      setValue("");
      setAviso("");
      onSend(text);
      return;
    }

    setEnviando(true);
    setAviso("");
    try {
      const resultado = await onSend(text, archivoActual);
      if (typeof resultado === "string" && resultado) {
        setAviso(resultado);
      } else if (resultado !== false) {
        setValue("");
        setAdjunto(null);
      }
    } catch (err) {
      setAviso(err instanceof Error ? err.message : "No se pudo preparar el archivo adjunto.");
    } finally {
      setEnviando(false);
    }
  };

  const onDragEnter = (e: DragEvent) => {
    if (ocupado || isStreaming || !e.dataTransfer?.types?.includes("Files")) return;
    e.preventDefault();
    dragDepthRef.current += 1;
    setArrastrando(true);
  };

  const onDragOver = (e: DragEvent) => {
    if (ocupado || isStreaming || !e.dataTransfer?.types?.includes("Files")) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  };

  const onDragLeave = (e: DragEvent) => {
    if (!e.dataTransfer?.types?.includes("Files")) return;
    e.preventDefault();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) setArrastrando(false);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    dragDepthRef.current = 0;
    setArrastrando(false);
    if (ocupado || isStreaming) return;
    const soltado = e.dataTransfer?.files?.[0];
    if (soltado) elegirArchivo(soltado);
  };

  const onPaste = (e: ClipboardEvent<HTMLTextAreaElement>) => {
    if (ocupado || isStreaming) return;
    const data = e.clipboardData;
    if (!data) return;
    let archivoPegado: File | null = null;
    if (data.items) {
      for (const item of Array.from(data.items)) {
        if (item.kind === "file") {
          archivoPegado = item.getAsFile();
          if (archivoPegado) break;
        }
      }
    }
    if (!archivoPegado && data.files?.length) {
      archivoPegado = data.files[0];
    }
    if (!archivoPegado) return;
    // Si viene texto plano distinto al nombre del archivo (p. ej. al copiar desde Word), dejamos pegar el texto.
    const textoPlano = data.getData("text/plain")?.trim();
    if (textoPlano && textoPlano !== archivoPegado.name) return;
    e.preventDefault();
    if (!archivoPegado.name) {
      const ext = archivoPegado.type.split("/")[1]?.replace(/[^a-z0-9]/gi, "") || "png";
      archivoPegado = new File([archivoPegado], `imagen-pegada.${ext}`, { type: archivoPegado.type || "image/png" });
    }
    elegirArchivo(archivoPegado);
  };

  const tipoAdjunto = adjunto ? clasificarArchivo(adjunto) : null;

  return (
    <div
      className="pluma-composer"
      onDragEnter={onDragEnter}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      {aviso && <p id={avisoId} className="practica-msg aviso pluma-composer-aviso" role="alert">{aviso}</p>}
      <div className={`pluma-composer-field${arrastrando ? " is-dragging" : ""}`}>
        {arrastrando && (
          <div className="pluma-composer-drop-hint" aria-live="polite">
            Suelta tu archivo aquí para adjuntarlo
          </div>
        )}
        {adjunto && (
          <div className="pluma-composer-adjunto-zona">
            <div className="pluma-composer-chip">
              {previewUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={previewUrl} alt={adjunto.name} className="pluma-composer-thumb" />
              ) : (
                <span className="pluma-composer-file-badge" aria-hidden="true">
                  {tipoAdjunto === "pdf" || tipoAdjunto === "documento" ? (
                    <FileTextIcon className="h-4 w-4" />
                  ) : (
                    <FileIcon className="h-4 w-4" />
                  )}
                  <small>{etiquetaExtension(adjunto)}</small>
                </span>
              )}
              <div className="pluma-composer-chip-info">
                <span className="pluma-composer-chip-name" title={adjunto.name}>{adjunto.name}</span>
                <span className="pluma-composer-chip-meta">
                  {ocupado ? "Preparando archivo…" : formatearTamano(adjunto.size)}
                </span>
              </div>
              <button
                type="button"
                className="pluma-composer-chip-remove"
                onClick={quitarAdjunto}
                disabled={ocupado}
                title="Quitar adjunto"
                aria-label="Quitar adjunto"
              >
                <CloseIcon className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
        <div className="pluma-composer-row">
          <input
            ref={archivoRef}
            type="file"
            hidden
            onChange={(e) => {
              const elegido = e.target.files?.[0];
              e.target.value = "";
              if (elegido) elegirArchivo(elegido);
            }}
          />
          <button
            ref={adjuntarBtnRef}
            type="button"
            disabled={ocupado || isStreaming}
            onClick={() => {
              onActividad?.();
              archivoRef.current?.click();
            }}
            className={`pluma-adjuntar${resaltado ? " is-highlighted" : ""}`}
            title="Adjuntar imagen, PDF, Word (.docx) o archivo de texto"
            aria-label="Adjuntar archivo"
          >
            <ClipIcon className="h-5 w-5" />
          </button>
          <textarea
            ref={ref}
            rows={1}
            value={value}
            disabled={ocupado}
            onChange={(e) => {
              setValue(e.target.value);
              setAviso("");
              if (e.target.value) onActividad?.();
            }}
            onPaste={onPaste}
            onKeyDown={(e) => {
              // En el teléfono no hay Mayús + Enter: Enter baja de línea y se envía con el botón.
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing
                && !window.matchMedia?.("(pointer: coarse)").matches) {
                e.preventDefault();
                void submit();
              }
            }}
            aria-label="Mensaje para EDÜKA"
            aria-describedby={aviso ? avisoId : undefined}
            aria-invalid={aviso ? true : undefined}
            placeholder={
              adjunto
                ? "¿Qué quieres revisar o preguntar sobre este archivo? (opcional)"
                : "Escribe un mensaje o adjunta un archivo…"
            }
            className="scroll-thin pluma-composer-input"
          />
          {isStreaming ? (
            <button onClick={onStop} title="Detener" aria-label="Detener" className="pluma-send">
              <StopIcon className="h-3.5 w-3.5" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void submit()}
              disabled={ocupado || (!adjunto && !value.trim())}
              aria-busy={ocupado || undefined}
              title={ocupado ? "Preparando archivo…" : "Enviar"}
              aria-label="Enviar"
              className="pluma-send"
            >
              <SendIcon />
            </button>
          )}
        </div>
      </div>
      <p className="pluma-composer-hint">
        Enter para enviar · Shift + Enter para nueva línea · Puedes arrastrar o pegar archivos
      </p>
    </div>
  );
}
