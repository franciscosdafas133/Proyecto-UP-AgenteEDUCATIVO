"use client";

import { useId, useState, type FormEvent } from "react";
import { marcar } from "@/app/desarrollador/acciones";
import { CAUSAS, MAX_NOTA } from "@/lib/desarrollador";

export type Marca = { causa: string; nota: string; resuelta: boolean };

const campo = "mt-1 block w-full rounded-xl border border-[#d4e1f7] bg-white px-3 py-2 text-sm text-[#00286b]";
const AVISO = {
  reposo: "",
  guardando: "Guardando…",
  guardado: "Guardado.",
  quitada: "Marca quitada.",
  error: "No se pudo guardar. Intenta de nuevo.",
} as const;

// Marca una respuesta del tutor «Por corregir», con su causa y una nota, o cambia la marca que ya tiene.
export function Marcar({ turnoId, marca }: { turnoId: string; marca: Marca | null }) {
  const id = useId();
  const [causa, setCausa] = useState(marca?.causa ?? "tutor");
  const [nota, setNota] = useState(marca?.nota ?? "");
  const [resuelta, setResuelta] = useState(marca?.resuelta ?? false);
  const [fase, setFase] = useState<keyof typeof AVISO>("reposo");
  const guardando = fase === "guardando";
  // El título sigue lo último guardado: la página nueva a veces no llega. Si llega otra marca, manda esa.
  const [guardada, setGuardada] = useState(marca);
  const servidor = JSON.stringify(marca);
  const [servidorVisto, setServidorVisto] = useState(servidor);
  if (servidor !== servidorVisto) {
    setServidorVisto(servidor);
    setGuardada(marca);
  }

  const enviar = async (nueva: string) => {
    if (guardando) return;
    setFase("guardando");
    let ok = false;
    try {
      const datos = new FormData();
      datos.set("turno", turnoId);
      datos.set("causa", nueva);
      datos.set("nota", nota);
      datos.set("resuelta", resuelta ? "1" : "");
      // Si se corta la red, lo escrito sigue en el formulario.
      ({ ok } = await marcar(datos));
    } catch {
      ok = false;
    } finally {
      setFase(!ok ? "error" : nueva ? "guardado" : "quitada");
      if (ok) setGuardada(nueva ? { causa: nueva, nota, resuelta } : null);
      if (ok && !nueva) {
        setNota("");
        setResuelta(false);
      }
    }
  };

  return (
    <details className="rounded-2xl border border-[#d4e1f7] bg-white px-4 py-3 text-sm text-[#00286b]">
      <summary className="cursor-pointer font-semibold text-[#0061ff]">
        {guardada ? `${guardada.resuelta ? "Resuelto" : "Por corregir"}: ${CAUSAS[guardada.causa] ?? guardada.causa}` : "Marcar por corregir"}
      </summary>
      <form className="mt-3 space-y-3" onSubmit={(evento: FormEvent) => { evento.preventDefault(); void enviar(causa); }}>
        <div>
          <label htmlFor={`${id}-causa`}>Causa</label>
          <span className="relative mt-1 block">
            <select
              id={`${id}-causa`}
              value={causa}
              onChange={(e) => setCausa(e.target.value)}
              className="block h-11 w-full appearance-none rounded-xl border border-[#d4e1f7] bg-white pl-3 pr-9 text-sm text-[#00286b]"
            >
              {Object.entries(CAUSAS).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
            </select>
            <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#44608f]">
              <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
        </div>
        <div>
          <label htmlFor={`${id}-nota`}>Nota</label>
          <textarea id={`${id}-nota`} value={nota} onChange={(e) => setNota(e.target.value)} rows={3} maxLength={MAX_NOTA} className={campo} />
        </div>
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={resuelta} onChange={(e) => setResuelta(e.target.checked)} className="h-4 w-4" />
          Ya se resolvió
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" disabled={guardando} className="min-h-11 rounded-xl bg-[#0061ff] px-4 font-semibold text-white hover:bg-[#0050d4] disabled:opacity-60">
            Guardar
          </button>
          {guardada && (
            <button type="button" disabled={guardando} onClick={() => void enviar("")} className="min-h-11 rounded-xl border border-[#d4e1f7] px-4 font-semibold hover:border-[#0061ff] disabled:opacity-60">
              Quitar la marca
            </button>
          )}
          <span role="status" className="text-xs text-[#44608f]">{AVISO[fase]}</span>
        </div>
      </form>
    </details>
  );
}
