"use client";

import { memo, useEffect, useId, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { formatearTamano } from "@/lib/preparar-adjunto";
import type { Message } from "@/lib/types";
import { textoParaAlumno } from "@/lib/visible";
import { AvatarEduka } from "./Marca";
import { CheckIcon, CopyIcon, FileIcon, FileTextIcon, ImageIcon, RefreshIcon, ThumbDownIcon, ThumbUpIcon } from "./icons";

export type EstadoValoracion =
  | { tipo: "guardando" }
  | { tipo: "guardada"; texto: string }
  | { tipo: "error"; texto: string };

interface Props {
  message: Message;
  streaming?: boolean;
  isLast?: boolean;
  onRegenerate?: () => void;
  // Turno guardado de la pregunta: la valoración va a ese turno. Sin él no hay 👍/👎.
  turnoValorable?: string;
  onValorar?: (msgId: string, turnoId: string, valor: 1 | -1 | null) => void;
  estadoValoracion?: EstadoValoracion;
}

function MessageBubble({ message, streaming, isLast, onRegenerate, turnoValorable, onValorar, estadoValoracion }: Props) {
  const [estadoCopia, setEstadoCopia] = useState<"pendiente" | "copiado" | "error" | null>(null);
  const preguntaValoracionId = useId();
  const isUser = message.role === "user";
  const visible = isUser ? message.content : paginasImpresasEnTexto(textoParaAlumno(message.content, streaming), streaming);

  useEffect(() => {
    if (estadoCopia !== "copiado") return;
    const tiempo = setTimeout(() => setEstadoCopia(null), 1500);
    return () => clearTimeout(tiempo);
  }, [estadoCopia]);

  const copy = async () => {
    if (estadoCopia === "pendiente") return;
    setEstadoCopia("pendiente");
    try {
      await navigator.clipboard.writeText(visible);
      setEstadoCopia("copiado");
    } catch {
      setEstadoCopia("error");
    }
  };

  if (isUser) {
    const adj = message.adjunto;
    return (
      <div className="flex justify-end">
        <div className="pluma-user-message max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5">
          {adj && (
            <div className="pluma-msg-adjunto">
              {adj.tipo === "imagen" && adj.previewUrl ? (
                <figure className="pluma-msg-adjunto-fig">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={adj.previewUrl} alt={adj.nombre} className="pluma-msg-adjunto-img" />
                  <figcaption className="pluma-msg-adjunto-cap" title={adj.nombre}>{adj.nombre}</figcaption>
                </figure>
              ) : (
                <div className="pluma-msg-adjunto-pill">
                  <span className="pluma-msg-adjunto-ico" aria-hidden="true">
                    {adj.tipo === "imagen" ? (
                      <ImageIcon className="h-4 w-4" />
                    ) : adj.tipo === "pdf" || adj.tipo === "documento" ? (
                      <FileTextIcon className="h-4 w-4" />
                    ) : (
                      <FileIcon className="h-4 w-4" />
                    )}
                  </span>
                  <span className="pluma-msg-adjunto-nombre" title={adj.nombre}>{adj.nombre}</span>
                  {adj.tamano !== undefined && (
                    <span className="pluma-msg-adjunto-tamano">{formatearTamano(adj.tamano)}</span>
                  )}
                </div>
              )}
            </div>
          )}
          {message.content && <div>{message.content}</div>}
        </div>
      </div>
    );
  }

  return (
    <div className="group flex gap-3">
      <div className="pluma-assistant-icon -mt-1 flex h-12 w-12 shrink-0 items-center justify-center">
        <AvatarEduka />
      </div>
      <div className="min-w-0 flex-1">
        {visible === "" && streaming ? (
          <TypingDots />
        ) : (
          <div className={`prose-chat ${streaming ? "cursor-blink" : ""}`}>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{visible}</ReactMarkdown>
          </div>
        )}

        {!streaming && message.interrumpido && message.content && (
          <p className="mt-2 text-sm text-amber-800 dark:text-amber-200">Respuesta incompleta</p>
        )}

        {!streaming && message.content && !message.interrumpido && (
          // Siempre visibles: ocultos hasta pasar el mouse, el alumno no encontraba 👍/👎 (prueba con la docente).
          <div data-acciones-respuesta className="pluma-respuesta-acciones">
            {onValorar && turnoValorable && (() => {
              const guardando = estadoValoracion?.tipo === "guardando";
              return (
                <div className="pluma-valoracion" role="group" aria-labelledby={preguntaValoracionId}>
                  <span id={preguntaValoracionId} className="pluma-valoracion-pregunta">¿Te sirvió?</span>
                  <div className="pluma-valoracion-botones">
                    {([
                      [1, "Sí, me sirvió", "Sí", ThumbUpIcon],
                      [-1, "No me sirvió", "No", ThumbDownIcon],
                    ] as const).map(([valor, etiqueta, texto, Icono]) => {
                      const elegido = message.valoracion === valor;
                      return (
                        <button
                          key={valor}
                          type="button"
                          onClick={() => { if (!guardando) onValorar(message.id, turnoValorable, elegido ? null : valor); }}
                          title={etiqueta}
                          aria-label={etiqueta}
                          aria-pressed={elegido}
                          aria-disabled={guardando}
                          className={`pluma-valoracion-btn${elegido ? " is-active" : ""}${elegido && valor === -1 ? " is-negative" : ""}`}
                        >
                          <Icono className="h-4 w-4 shrink-0" />
                          <span>{texto}</span>
                        </button>
                      );
                    })}
                  </div>
                  {estadoValoracion && estadoValoracion.tipo !== "guardando" && (
                    // El anuncio para lectores de pantalla vive en Chat.tsx (evita doble lectura).
                    <span
                      data-estado-valoracion={estadoValoracion.tipo}
                      className={`pluma-valoracion-estado${estadoValoracion.tipo === "error" ? " is-error" : ""}`}
                    >
                      {estadoValoracion.texto}
                    </span>
                  )}
                </div>
              );
            })()}
            <div className="pluma-respuesta-utilidades">
              <button type="button" onClick={copy} title="Copiar" aria-label="Copiar respuesta"
                className="pluma-accion-icon">
                {estadoCopia === "copiado" ? <CheckIcon /> : <CopyIcon />}
              </button>
              {isLast && onRegenerate && (
                <button type="button" onClick={onRegenerate} title="Regenerar respuesta" aria-label="Regenerar respuesta"
                  className="pluma-accion-icon">
                  <RefreshIcon />
                </button>
              )}
            </div>
          </div>
        )}
        <p role="status" className={estadoCopia === "error" ? "mt-1 text-sm text-red-700 dark:text-red-300" : "sr-only"}>
          {estadoCopia === "error" ? "No se pudo copiar la respuesta." : estadoCopia === "copiado" ? "Copiado" : ""}
        </p>
      </div>
    </div>
  );
}

function TypingDots() {
  return (
    <div className="flex h-7 items-center gap-1" aria-hidden="true">
      {[0, 150, 300].map((d) => (
        <span key={d} className="h-2 w-2 animate-bounce rounded-full bg-zinc-400"
          style={{ animationDelay: `${d}ms` }} />
      ))}
    </div>
  );
}

export default memo(MessageBubble);
