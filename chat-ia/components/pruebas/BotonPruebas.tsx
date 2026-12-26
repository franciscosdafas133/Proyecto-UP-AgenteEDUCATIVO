"use client";

import { usePathname } from "next/navigation";
import "./franja.css";

/** «Modo de pruebas», en todas las páginas de quien puede probar. /desarrollador ya lo tiene en su menú. */
export default function BotonPruebas() {
  if (/^\/(pruebas|desarrollador)(\/|$)/.test(usePathname())) return null;
  return (
    <div className="franja-prueba franja-boton flex justify-end border-b border-[#d4e1f7] bg-white px-3 dark:border-[#2a3f66] dark:bg-[#122038] md:px-6">
      {/* Enlace normal: así la página se carga entera y el layout vuelve a mirar las galletas. */}
      <a href="/pruebas" className="group flex min-h-11 items-center text-sm font-semibold text-[#0061ff] dark:text-[#67e7ff]">
        <span className="rounded-full border border-current px-4 py-1 group-hover:bg-[#eef3fc] dark:group-hover:bg-[#1a2d4d]">Modo de pruebas</span>
      </a>
    </div>
  );
}
