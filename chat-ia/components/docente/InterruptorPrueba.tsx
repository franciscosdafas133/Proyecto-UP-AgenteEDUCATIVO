"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { cambiarDatosPrueba } from "@/app/docente/datos-prueba";

// Encendido: 15 alumnos demo por sección reciben datos de prueba. Apagado: se borran.
export function InterruptorPrueba({ activo }: { activo: boolean }) {
  const router = useRouter();
  const [encendido, setEncendido] = useState(activo);
  const [error, setError] = useState<string | null>(null);
  const [pendiente, iniciar] = useTransition();

  const cambiar = () => {
    const siguiente = !encendido;
    setError(null);
    iniciar(async () => {
      const resultado = await cambiarDatosPrueba(siguiente);
      if (!resultado.ok) {
        setError(resultado.mensaje ?? "No se pudo cambiar.");
        router.refresh();
        return;
      }
      setEncendido(siguiente);
      router.refresh();
    });
  };

  return (
    <div className="flex flex-wrap items-center gap-3 text-xs" aria-live="polite">
      {encendido && !pendiente && (
        <span className="rounded-lg bg-[#fff4dc] px-3 py-1.5 font-semibold text-[#8a5a00]">Maqueta con datos de prueba</span>
      )}
      {pendiente && <span className="text-[#44608f]">{encendido ? "Borrando datos de prueba…" : "Creando datos de prueba…"}</span>}
      {error && <span className="text-[#b45309]">{error}</span>}
      <button
        type="button"
        role="switch"
        aria-checked={encendido}
        disabled={pendiente}
        onClick={cambiar}
        className="inline-flex items-center gap-2 font-semibold text-[#00286b] disabled:opacity-60"
        title={encendido ? "Apagar: borra los datos de prueba" : "Encender: llena la sala con 15 alumnos de prueba por sección"}
      >
        Datos de prueba
        <span className={`relative inline-block h-5 w-9 rounded-full transition ${encendido ? "bg-[#0061ff]" : "bg-[#c5d0e6]"}`}>
          <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all ${encendido ? "left-[1.125rem]" : "left-0.5"}`} />
        </span>
      </button>
    </div>
  );
}
