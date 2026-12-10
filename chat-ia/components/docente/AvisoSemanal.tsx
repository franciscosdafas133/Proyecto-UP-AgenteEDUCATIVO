"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

export type PuntoAviso = { titulo: string; detalle: string; accion: string; href: string };

// Aparece la primera vez que el docente entra cada semana. Se guarda en este navegador.
export function AvisoSemanal({ clave, saludo, puntos }: { clave: string; saludo: string; puntos: PuntoAviso[] }) {
  const [abierto, setAbierto] = useState(false);
  const dialogo = useRef<HTMLDivElement>(null);
  const almacen = `eduka-aviso-semanal:${clave}`;

  useEffect(() => {
    if (puntos.length === 0) return;
    try {
      if (!localStorage.getItem(almacen)) setAbierto(true);
    } catch {
      // Sin almacenamiento local no se muestra: aparecería en cada visita.
    }
  }, [almacen, puntos.length]);

  useEffect(() => {
    if (!abierto) return;
    dialogo.current?.focus();
    const tecla = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") cerrar();
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  });

  function cerrar() {
    try {
      localStorage.setItem(almacen, new Date().toISOString());
    } catch {
      // Igual se cierra.
    }
    setAbierto(false);
  }

  if (!abierto) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-[#0e1f45]/40 px-4 pt-20 backdrop-blur-[2px]" onClick={cerrar}>
      <div
        ref={dialogo}
        role="dialog"
        aria-modal="true"
        aria-labelledby="aviso-semanal-titulo"
        tabIndex={-1}
        onClick={(evento) => evento.stopPropagation()}
        className="w-full max-w-xl rounded-3xl bg-white p-7 shadow-2xl outline-none"
      >
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#0061ff]">Tu semana con EDÜKA</p>
        <h2 id="aviso-semanal-titulo" className="mt-2 text-2xl font-bold leading-tight" style={{ fontFamily: "var(--font-display)" }}>
          {saludo}. Esto es lo más importante de la semana.
        </h2>
        <ul className="mt-5 divide-y divide-[#eef3fc] border-y border-[#eef3fc]">
          {puntos.map((punto) => (
            <li key={punto.titulo} className="flex items-center justify-between gap-4 py-4">
              <div className="min-w-0">
                <p className="font-semibold">{punto.titulo}</p>
                <p className="mt-0.5 text-sm text-[#44608f]">{punto.detalle}</p>
              </div>
              <Link href={punto.href} onClick={cerrar}
                className="shrink-0 rounded-xl border border-[#d4e1f7] px-4 py-2 text-sm font-semibold text-[#0061ff] transition hover:border-[#0061ff]">
                {punto.accion}
              </Link>
            </li>
          ))}
        </ul>
        <div className="mt-5 flex flex-wrap items-center gap-4">
          <button type="button" onClick={cerrar} className="rounded-xl bg-[#0061ff] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#0050d4]">
            Ir al resumen completo
          </button>
          <button type="button" onClick={cerrar} className="text-sm font-semibold text-[#00286b] hover:text-[#0061ff]">Cerrar</button>
          <span className="ml-auto text-xs text-[#44608f]">Aparece una vez por semana</span>
        </div>
      </div>
    </div>
  );
}
