"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { validarEtiqueta } from "@/app/desarrollador/acciones";

// Confirmar o descartar un error de la IA. Cambia al instante y luego refresca la página.
// Lo confirmado llega a «Mi repaso» del alumno.
export function Revisar({ turnoId, validado }: { turnoId: string; validado: boolean | null | undefined }) {
  const router = useRouter();
  const [estado, setEstado] = useState<boolean | null>(validado ?? null);
  const [error, setError] = useState(false);
  const [pendiente, iniciar] = useTransition();

  const marcar = (ok: boolean | null) => {
    const previo = estado;
    setEstado(ok);
    setError(false);
    iniciar(async () => {
      const datos = new FormData();
      datos.set("turno", turnoId);
      datos.set("ok", ok === null ? "" : ok ? "1" : "0");
      const resultado = await validarEtiqueta(datos);
      if (!resultado.ok) {
        setEstado(previo);
        setError(true);
        return;
      }
      router.refresh();
    });
  };

  const boton = "rounded-full border px-3 py-1 text-xs font-semibold transition disabled:opacity-60";
  return (
    <div className="flex flex-wrap items-center gap-2" aria-live="polite">
      {estado === null ? (
        <>
          <button type="button" disabled={pendiente} onClick={() => marcar(true)}
            className={`${boton} border-[#0061ff] text-[#0061ff] hover:bg-[#0061ff] hover:text-white`}>
            Es un error
          </button>
          <button type="button" disabled={pendiente} onClick={() => marcar(false)}
            className={`${boton} border-[#d4e1f7] text-[#44608f] hover:bg-[#eef3fc]`}>
            No lo es
          </button>
        </>
      ) : (
        <>
          <span className="text-xs text-[#44608f]">{estado ? "✓ Error confirmado" : "✗ Descartado"}</span>
          <button type="button" disabled={pendiente} onClick={() => marcar(null)} className="text-xs text-[#0061ff] hover:underline disabled:opacity-60">
            Deshacer
          </button>
        </>
      )}
      {pendiente && <span className="text-xs text-[#44608f]">Guardando…</span>}
      {error && <span className="text-xs text-[#b45309]">No se pudo guardar. Intenta de nuevo.</span>}
    </div>
  );
}
