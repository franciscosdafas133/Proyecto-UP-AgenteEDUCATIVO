"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { decidir } from "@/app/desarrollador/diagnostico/acciones";
import type { Decidida } from "@/lib/diagnostico-datos";

const AVISO = {
  reposo: "",
  guardando: "Guardando…",
  ok: "Guardado.",
  cambio: "Otra persona ya lo había decidido y no se guardó lo tuyo. Mira lo que hay ahora.",
  error: "No se pudo guardar. Intenta de nuevo.",
} as const;

export type Boton = { texto: string; decisiones: Decidida[] };

/** Botones que guardan al tocarlos. Lo decidido llega con la página nueva. */
export function Decidir({ intento, botones }: { intento: string; botones: Boton[] }) {
  const router = useRouter();
  const [fase, setFase] = useState<keyof typeof AVISO>("reposo");
  const guardando = fase === "guardando";

  const enviar = async (decisiones: Decidida[]) => {
    if (guardando) return;
    setFase("guardando");
    let estado: "ok" | "cambio" | "error" = "error";
    try {
      estado = await decidir(intento, decisiones);
    } catch {
      estado = "error";
    } finally {
      setFase(estado);
      if (estado !== "error") router.refresh();
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2" data-sin-guardar={guardando ? "" : undefined}>
      {botones.map(({ texto, decisiones }) => (
        <button key={texto} type="button" disabled={guardando} onClick={() => void enviar(decisiones)}
          className="inline-flex min-h-11 items-center rounded-full border border-[#0061ff] bg-white px-4 text-sm font-semibold text-[#0061ff] transition hover:bg-[#0061ff] hover:text-white disabled:opacity-60">
          {texto}
        </button>
      ))}
      <span role="status" className={`text-sm ${fase === "error" || fase === "cambio" ? "text-[#b45309]" : "text-[#44608f]"}`}>{AVISO[fase]}</span>
    </div>
  );
}
