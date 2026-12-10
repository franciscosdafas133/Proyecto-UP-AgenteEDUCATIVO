"use client";

import { memo, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message } from "@/lib/types";
import { textoParaAlumno } from "@/lib/visible";
import { AvatarEduka } from "./Marca";
import { CheckIcon, CopyIcon, RefreshIcon, ThumbDownIcon, ThumbUpIcon } from "./icons";

interface Props {
  message: Message;
  streaming?: boolean;
  isLast?: boolean;
  onRegenerate?: () => void;
  // Turno guardado de la pregunta: la valoración va a ese turno. Sin él no hay 👍/👎.
  turnoValorable?: string;
  onValorar?: (msgId: string, turnoId: string, valor: 1 | -1 | null) => void;
}

function MessageBubble({ message, streaming, isLast, onRegenerate, turnoValorable, onValorar }: Props) {
  const [estadoCopia, setEstadoCopia] = useState<"pendiente" | "copiado" | "error" | null>(null);
  const isUser = message.role === "user";
  const visible = isUser ? message.content : textoParaAlumno(message.content, streaming);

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
    return (
      <div className="flex justify-end">
        <div className="pluma-user-message max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="group flex gap-3">
      <div className="pluma-assistant-icon mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full">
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
          <div data-acciones-respuesta className="mt-2 flex gap-1 text-zinc-500">
            <button onClick={copy} title="Copiar" aria-label="Copiar respuesta"
              className="rounded-md p-1.5 hover:bg-zinc-100 focus-visible:opacity-100 dark:hover:bg-zinc-800">
              {estadoCopia === "copiado" ? <CheckIcon /> : <CopyIcon />}
            </button>
            {onValorar && turnoValorable && ([
              [1, "Me sirvió", ThumbUpIcon],
              [-1, "No me sirvió", ThumbDownIcon],
            ] as const).map(([valor, etiqueta, Icono]) => {
              const elegido = message.valoracion === valor;
              return (
                <button key={valor} onClick={() => onValorar(message.id, turnoValorable, elegido ? null : valor)} title={etiqueta}
                  aria-label={etiqueta} aria-pressed={elegido}
                  className={`rounded-md p-1.5 hover:bg-zinc-100 focus-visible:opacity-100 dark:hover:bg-zinc-800 ${elegido ? "text-[#0061ff] dark:text-[#67e7ff]" : ""}`}>
                  <Icono />
                </button>
              );
            })}
            {isLast && onRegenerate && (
              <button onClick={onRegenerate} title="Regenerar respuesta" aria-label="Regenerar respuesta"
                className="rounded-md p-1.5 hover:bg-zinc-100 focus-visible:opacity-100 dark:hover:bg-zinc-800">
                <RefreshIcon />
              </button>
            )}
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
