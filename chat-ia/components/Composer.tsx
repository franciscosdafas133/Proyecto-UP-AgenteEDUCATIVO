"use client";

import { useEffect, useRef, useState } from "react";
import { SendIcon, StopIcon } from "./icons";

interface Props {
  onSend: (text: string) => void;
  onStop: () => void;
  isStreaming: boolean;
}

export default function Composer({ onSend, onStop, isStreaming }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  // Autoajusta la altura del textarea
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value]);

  useEffect(() => ref.current?.focus(), []);

  const submit = () => {
    const text = value.trim();
    if (!text || isStreaming) return;
    onSend(text);
    setValue("");
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-4">
      <div className="flex items-end gap-2 rounded-3xl border border-zinc-200 bg-white p-2 shadow-sm focus-within:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:focus-within:border-zinc-500">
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
          className="scroll-thin max-h-[200px] flex-1 resize-none bg-transparent px-3 py-2 outline-none placeholder:text-zinc-400"
        />
        {isStreaming ? (
          <button onClick={onStop} title="Detener" aria-label="Detener"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-zinc-900 text-white dark:bg-white dark:text-zinc-900">
            <StopIcon className="h-3.5 w-3.5" />
          </button>
        ) : (
          <button onClick={submit} disabled={!value.trim()} title="Enviar" aria-label="Enviar"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-zinc-900 text-white transition disabled:opacity-30 dark:bg-white dark:text-zinc-900">
            <SendIcon />
          </button>
        )}
      </div>
      <p className="mt-2 text-center text-xs text-zinc-400">
        Enter para enviar · Shift + Enter para nueva línea
      </p>
    </div>
  );
}
