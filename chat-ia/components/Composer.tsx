"use client";

import { useEffect, useRef, useState } from "react";
import { SendIcon, StopIcon } from "./icons";

interface Props {
  onSend: (text: string) => void;
  onStop: () => void;
  isStreaming: boolean;
  visible: boolean;
}

export default function Composer({ onSend, onStop, isStreaming, visible }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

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
