"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { FECHAS_PRUEBA } from "@/lib/calendario";

const LARGA = new Intl.DateTimeFormat("es-PE", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
const etiqueta = (dia: string) => {
  const texto = LARGA.format(new Date(dia)).replace(",", "");
  return texto[0].toUpperCase() + texto.slice(1);
};

const ContextoFecha = createContext<{ fecha: string; setFecha: (dia: string) => void } | null>(null);

/** Comparte la fecha elegida en /pruebas con los formularios que abren una cuenta simulada. */
export function ProveedorFecha({ inicial = "", children }: { inicial?: string; children: ReactNode }) {
  const [fecha, setFecha] = useState(inicial);
  return <ContextoFecha.Provider value={{ fecha, setFecha }}>{children}</ContextoFecha.Provider>;
}

export function useFechaElegida(): string | undefined {
  return useContext(ContextoFecha)?.fecha;
}

/** Lista de fechas del curso (4/1 al 18/2) para ensayar en /pruebas. */
export function SelectorFecha() {
  const ctx = useContext(ContextoFecha);
  if (!ctx) return null;
  return (
    <label className="flex max-w-full flex-wrap items-center gap-2 text-sm font-semibold">
      <span>Fecha del curso</span>
      <span className="relative max-w-full">
        <select
          name="fecha"
          value={ctx.fecha}
          onChange={(e) => ctx.setFecha(e.target.value)}
          className="h-11 w-full appearance-none rounded-full border border-[#d4e1f7] bg-white pl-4 pr-10 text-sm font-semibold text-[#00286b] transition hover:border-[#0061ff] focus:border-[#0061ff] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0061ff]"
        >
          <option value="">Hoy (fecha real)</option>
          {FECHAS_PRUEBA.map((dia) => (
            <option key={dia} value={dia}>{etiqueta(dia)}</option>
          ))}
        </select>
        <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#44608f]">
          <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    </label>
  );
}
