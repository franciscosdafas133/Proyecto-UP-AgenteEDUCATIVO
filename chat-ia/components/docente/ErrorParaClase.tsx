"use client";

import { useState } from "react";

export type ErrorVisible = { etiqueta: string; enunciado: string; correcta: string; copia: string };

// Un error de práctica para comentar en clase: se copia con su respuesta y se puede pasar al siguiente.
export function ErrorParaClase({ errores }: { errores: ErrorVisible[] }) {
  const [indice, setIndice] = useState(0);
  const [copiado, setCopiado] = useState<"si" | "no" | null>(null);
  if (errores.length === 0) {
    return <p className="mt-4 rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">Todavía no hay errores en las prácticas.</p>;
  }
  const error = errores[indice % errores.length];
  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(error.copia);
      setCopiado("si");
    } catch {
      setCopiado("no");
    }
  };
  return (
    <div className="mt-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#44608f]">{error.etiqueta}</p>
      <p className="mt-3 rounded-2xl bg-[#f5f8ff] px-4 py-3 text-sm leading-6">{error.enunciado}</p>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button type="button" onClick={copiar}
          className="rounded-xl bg-[#0061ff] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#0050d4]">
          Copiar para la clase
        </button>
        {errores.length > 1 && (
          <button type="button" onClick={() => { setIndice((n) => (n + 1) % errores.length); setCopiado(null); }}
            className="rounded-xl border border-[#d4e1f7] px-4 py-2 text-sm font-semibold transition hover:border-[#0061ff] hover:text-[#0061ff]">
            Ver otro error
          </button>
        )}
        <span className="text-xs text-[#44608f]" aria-live="polite">
          {copiado === "si" ? "Copiado, con la respuesta correcta." : copiado === "no" ? "No se pudo copiar." : ""}
        </span>
      </div>
    </div>
  );
}
