"use client";

import { useEffect, useState } from "react";

// Botón de la maqueta que todavía no hace nada: al pulsarlo avisa «Próximamente».
export function Proximamente({ children, className }: { children: React.ReactNode; className?: string }) {
  const [aviso, setAviso] = useState(false);
  useEffect(() => {
    if (!aviso) return;
    const reloj = setTimeout(() => setAviso(false), 2200);
    return () => clearTimeout(reloj);
  }, [aviso]);
  return (
    <span className="relative inline-flex">
      <button type="button" onClick={() => setAviso(true)} className={className}>
        {children}
      </button>
      <span
        role="status"
        className={`pointer-events-none absolute left-1/2 top-full z-10 mt-1.5 -translate-x-1/2 whitespace-nowrap rounded-full bg-[#00286b] px-3 py-1 text-xs font-semibold text-white shadow transition ${aviso ? "opacity-100" : "opacity-0"}`}
      >
        {aviso ? "Próximamente" : ""}
      </span>
    </span>
  );
}
