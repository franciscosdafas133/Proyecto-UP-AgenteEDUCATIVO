"use client";

import { useId, useState, useTransition, type FormEvent } from "react";
import { marcar } from "@/app/desarrollador/acciones";
import { CAUSAS, MAX_NOTA } from "@/lib/desarrollador";

export type Marca = { causa: string; nota: string; resuelta: boolean };

const campo = "mt-1 block w-full rounded-xl border border-[#d4e1f7] bg-white px-3 py-2 text-sm text-[#00286b]";

// Marca una respuesta del tutor «Por corregir», con su causa y una nota, o cambia la marca que ya tiene.
export function Marcar({ turnoId, marca }: { turnoId: string; marca: Marca | null }) {
  const id = useId();
  const [causa, setCausa] = useState(marca?.causa ?? "tutor");
  const [nota, setNota] = useState(marca?.nota ?? "");
  const [resuelta, setResuelta] = useState(marca?.resuelta ?? false);
  const [aviso, setAviso] = useState("");
  const [pendiente, iniciar] = useTransition();

  const enviar = (nueva: string) => {
    setAviso("");
    iniciar(async () => {
      const datos = new FormData();
      datos.set("turno", turnoId);
      datos.set("causa", nueva);
      datos.set("nota", nota);
      datos.set("resuelta", resuelta ? "1" : "");
      // Si se corta la red, lo escrito sigue en el formulario.
      const { ok } = await marcar(datos).catch(() => ({ ok: false }));
      setAviso(!ok ? "No se pudo guardar. Intenta de nuevo." : nueva ? "Guardado." : "Marca quitada.");
      if (ok && !nueva) {
        setNota("");
        setResuelta(false);
      }
    });
  };

  return (
    <details className="rounded-2xl border border-[#d4e1f7] bg-white px-4 py-3 text-sm text-[#00286b]">
      <summary className="cursor-pointer font-semibold text-[#0061ff]">
        {marca ? `${marca.resuelta ? "Resuelto" : "Por corregir"}: ${CAUSAS[marca.causa] ?? marca.causa}` : "Marcar por corregir"}
      </summary>
      <form className="mt-3 space-y-3" onSubmit={(evento: FormEvent) => { evento.preventDefault(); enviar(causa); }}>
        <div>
          <label htmlFor={`${id}-causa`}>Causa</label>
          <select id={`${id}-causa`} value={causa} onChange={(e) => setCausa(e.target.value)} className={campo}>
            {Object.entries(CAUSAS).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
          </select>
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
          <button type="submit" disabled={pendiente} className="min-h-11 rounded-xl bg-[#0061ff] px-4 font-semibold text-white hover:bg-[#0050d4] disabled:opacity-60">
            Guardar
          </button>
          {marca && (
            <button type="button" disabled={pendiente} onClick={() => enviar("")} className="min-h-11 rounded-xl border border-[#d4e1f7] px-4 font-semibold hover:border-[#0061ff] disabled:opacity-60">
              Quitar la marca
            </button>
          )}
          <span role="status" className="text-xs text-[#44608f]">{pendiente ? "Guardando…" : aviso}</span>
        </div>
      </form>
    </details>
  );
}
