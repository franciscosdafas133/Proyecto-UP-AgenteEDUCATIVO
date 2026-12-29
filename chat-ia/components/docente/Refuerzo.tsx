"use client";

import { useRef, useState, useTransition } from "react";
import { deshacerTrabajado, marcarTrabajado } from "@/app/docente/refuerzos";
import { FORMAS } from "@/lib/refuerzos";

const boton = "w-full rounded-xl px-4 py-2 text-sm font-semibold transition disabled:opacity-60";

/** «Marcar como trabajado». `marca` es la última vez que se hizo; si fue hoy, no se marca otra vez. */
export function Refuerzo({ seccion, tema, marca }: {
  /** Sin ella hay varias y falta elegir. */
  seccion?: string;
  tema: string;
  marca: { id: string; dia: string; deHoy: boolean } | null;
}) {
  const [abierto, setAbierto] = useState(false);
  const [formas, setFormas] = useState<string[]>([]);
  const [aviso, setAviso] = useState("");
  const [pendiente, iniciar] = useTransition();
  const zona = useRef<HTMLDivElement>(null);

  const enviar = (accion: () => Promise<{ ok: boolean; mensaje?: string }>) => {
    setAviso("");
    iniciar(async () => {
      const resultado = await accion().catch(() => ({ ok: false, mensaje: "No se pudo guardar el cambio. Inténtalo de nuevo." }));
      if (!resultado.ok) return setAviso(resultado.mensaje ?? "No se pudo guardar.");
      setAbierto(false);
      setFormas([]);
      // El botón pulsado desaparece: el foco se queda en la tarjeta.
      zona.current?.focus();
    });
  };

  return (
    <div ref={zona} tabIndex={-1} className="flex flex-col gap-2 text-sm outline-none">
      <div role="status">
        {marca && <p className="font-semibold">Trabajado el {marca.dia}</p>}
      </div>
      {marca && (
        <button type="button" disabled={pendiente} onClick={() => enviar(() => deshacerTrabajado(marca.id))}
          className="self-start py-1 font-semibold text-[#67e7ff] underline disabled:opacity-60">
          Deshacer
        </button>
      )}
      {!marca?.deHoy && (
        <button type="button" aria-expanded={abierto} disabled={pendiente}
          onClick={() => { setAviso(seccion ? "" : "Elige una sección primero."); setAbierto(Boolean(seccion) && !abierto); }}
          className={`${boton} border border-white/30 text-white hover:bg-white/10`}>
          Marcar como trabajado
        </button>
      )}
      {!marca?.deHoy && abierto && seccion && (
        <fieldset disabled={pendiente}>
          <legend className="py-1 font-semibold">¿Cómo lo reforzaste?</legend>
          {FORMAS.map(([id, nombre]) => (
            <label key={id} className="flex items-center gap-2 py-1.5">
              <input type="checkbox" checked={formas.includes(id)} className="h-4 w-4"
                onChange={() => setFormas((antes) => antes.includes(id) ? antes.filter((otra) => otra !== id) : [...antes, id])} />
              {nombre}
            </label>
          ))}
          <button type="button" disabled={formas.length === 0} onClick={() => enviar(() => marcarTrabajado(seccion, tema, formas))}
            className={`${boton} mt-2 bg-white text-[#00286b] hover:bg-[#e7f0ff]`}>
            {pendiente ? "Guardando…" : "Guardar"}
          </button>
        </fieldset>
      )}
      <p role="alert">{aviso}</p>
    </div>
  );
}
