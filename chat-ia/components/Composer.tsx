"use client";

import { useEffect, useId, useRef, useState } from "react";
import { MAX_CONSULTA_FOTO, PEDIR_CONSULTA_FOTO } from "@/lib/consulta-foto";
import { TIPOS_FOTO } from "@/lib/preparar-foto";
import { ClipIcon, SendIcon, StopIcon } from "./icons";

interface Props {
  onSend: (text: string) => void;
  onStop: () => void;
  isStreaming: boolean;
  visible: boolean;
  /** Foto o PDF de una página escrita a mano: se revisa dentro del chat. */
  onAdjuntar: (archivo: File, consulta: string) => void;
}

export default function Composer({ onSend, onStop, isStreaming, visible, onAdjuntar }: Props) {
  const [value, setValue] = useState("");
  const [adjunto, setAdjunto] = useState<File | null>(null);
  const [aviso, setAviso] = useState("");
  const avisoId = useId();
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
    if (isStreaming) return;
    if (adjunto) {
      if (!text || text.length > MAX_CONSULTA_FOTO) {
        setAviso(text ? `Escribe una consulta de hasta ${MAX_CONSULTA_FOTO} caracteres.` : PEDIR_CONSULTA_FOTO);
        ref.current?.focus();
        return;
      }
      onAdjuntar(adjunto, text);
      setAdjunto(null);
      setAviso("");
    } else {
      if (!text) return;
      onSend(text);
    }
    setValue("");
  };

  return (
    <div className="pluma-composer">
      {adjunto && <div className="pluma-composer-adjunto">
        <span>{adjunto.name}</span>
        <button type="button" className="practica-btn" onClick={() => {
          setAdjunto(null);
          setAviso("");
          ref.current?.focus();
        }}>Quitar adjunto</button>
      </div>}
      {aviso && <p id={avisoId} className="practica-msg aviso" role="alert">{aviso}</p>}
      <div className="pluma-composer-field">
        <input ref={archivo} type="file" accept={TIPOS_FOTO} hidden
          onChange={(e) => {
            const elegido = e.target.files?.[0];
            e.target.value = "";
            if (elegido) {
              setAdjunto(elegido);
              ref.current?.focus();
            }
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
          onChange={(e) => { setValue(e.target.value); setAviso(""); }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          aria-label="Mensaje para el tutor"
          aria-describedby={aviso ? avisoId : undefined}
          aria-invalid={aviso ? true : undefined}
          placeholder="Escribe un mensaje…"
          className="scroll-thin pluma-composer-input"
        />
        {isStreaming ? (
          <button onClick={onStop} title="Detener" aria-label="Detener"
            className="pluma-send">
            <StopIcon className="h-3.5 w-3.5" />
          </button>
        ) : (
          <button onClick={submit} disabled={!adjunto && !value.trim()} title="Enviar" aria-label="Enviar"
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
