"use client";

import { useEffect, useRef, useState } from "react";
import { TIPOS_FOTO } from "@/lib/preparar-foto";
import { ClipIcon, SendIcon, StopIcon } from "./icons";

interface Props {
  onSend: (text: string) => void;
  onStop: () => void;
  isStreaming: boolean;
  visible: boolean;
  /** Foto o PDF de una página escrita a mano: se revisa dentro del chat. */
  onAdjuntar: (archivo: File) => void;
}

export default function Composer({ onSend, onStop, isStreaming, visible, onAdjuntar }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const archivo = useRef<HTMLInputElement>(null);

  // Autoajusta la altura del textarea
  useEffect(() => {
    const el = ref.current;
    if (!el || !visible) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value, visible]);

  const submit = () => {
    const text = value.trim();
    if (!text || isStreaming) return;
    onSend(text);
    setValue("");
  };

  return (
    <div className="pluma-composer">
      <div className="pluma-composer-field">
        <input ref={archivo} type="file" accept={TIPOS_FOTO} hidden
          onChange={(e) => {
            const elegido = e.target.files?.[0];
            e.target.value = "";
            if (elegido) onAdjuntar(elegido);
          }} />
        <button type="button" onClick={() => archivo.current?.click()} className="pluma-adjuntar"
          title="Revisar un texto escrito a mano (JPEG, PNG o PDF de una página)"
          aria-label="Adjuntar foto o PDF de un texto a mano">
          <ClipIcon className="h-5 w-5" />
        </button>
        <textarea
          ref={ref}
          rows={1}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          aria-label="Mensaje para Pluma"
          placeholder="Escribe un mensaje…"
          className="scroll-thin pluma-composer-input"
        />
        {isStreaming ? (
          <button onClick={onStop} title="Detener" aria-label="Detener"
            className="pluma-send">
            <StopIcon className="h-3.5 w-3.5" />
          </button>
        ) : (
          <button onClick={submit} disabled={!value.trim()} title="Enviar" aria-label="Enviar"
            className="pluma-send">
            <SendIcon />
          </button>
        )}
      </div>
      <p className="pluma-composer-hint">
        Enter para enviar · Shift + Enter para nueva línea
      </p>
    </div>
  );
}
