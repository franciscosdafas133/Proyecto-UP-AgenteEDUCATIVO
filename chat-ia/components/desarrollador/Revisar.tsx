"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { validarEtiqueta } from "@/app/desarrollador/acciones";

const AVISO = {
  reposo: "",
  guardando: "Guardando…",
  guardado: "Guardado.",
  error: "No se pudo guardar. Intenta de nuevo.",
} as const;

// Confirmar o descartar un error de la IA. Cambia al instante y luego refresca la página.
// Lo confirmado llega a «Mi repaso» del alumno.
export function Revisar({ turnoId, validado }: { turnoId: string; validado: boolean | null | undefined }) {
  const router = useRouter();
  const [estado, setEstado] = useState<boolean | null>(validado ?? null);
  const [fase, setFase] = useState<keyof typeof AVISO>("reposo");
  const guardando = fase === "guardando";

  const marcar = async (ok: boolean | null) => {
    if (guardando) return;
    const previo = estado;
    setEstado(ok);
    setFase("guardando");
    let guardado = false;
    try {
      const datos = new FormData();
      datos.set("turno", turnoId);
      datos.set("ok", ok === null ? "" : ok ? "1" : "0");
      ({ ok: guardado } = await validarEtiqueta(datos));
    } catch {
      guardado = false;
    } finally {
      if (guardado) {
        setFase("guardado");
        router.refresh();
      } else {
        setEstado(previo);
        setFase("error");
      }
    }
  };

  const boton = "inline-flex min-h-11 items-center rounded-full border px-4 text-xs font-semibold transition disabled:opacity-60";
  return (
    <div className="flex flex-wrap items-center gap-2">
      {estado === null ? (
        <>
          <button type="button" disabled={guardando} onClick={() => void marcar(true)}
            className={`${boton} border-[#0061ff] text-[#0061ff] hover:bg-[#0061ff] hover:text-white`}>
            Es un error
          </button>
          <button type="button" disabled={guardando} onClick={() => void marcar(false)}
            className={`${boton} border-[#d4e1f7] text-[#44608f] hover:bg-[#eef3fc]`}>
            No lo es
          </button>
        </>
      ) : (
        <>
          <span className="text-xs text-[#44608f]">{estado ? "✓ Error confirmado" : "✗ Descartado"}</span>
          <button type="button" disabled={guardando} onClick={() => void marcar(null)} className="inline-flex min-h-11 items-center px-2 text-xs font-semibold text-[#0061ff] hover:underline disabled:opacity-60">
            Deshacer
          </button>
        </>
      )}
      <span role="status" className={`text-xs ${fase === "error" ? "text-[#b45309]" : "text-[#44608f]"}`}>{AVISO[fase]}</span>
    </div>
  );
}
