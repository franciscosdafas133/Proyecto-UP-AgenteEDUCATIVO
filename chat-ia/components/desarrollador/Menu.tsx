"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

const BASE = "/desarrollador";
const PARTES = [
  [BASE, "Inicio"],
  [`${BASE}/alumnos`, "Alumnos"],
  [`${BASE}?pestana=conversaciones`, "Conversaciones"],
  [`${BASE}?pestana=encuesta`, "Encuesta"],
  [`${BASE}?pestana=practica`, "Práctica y quiz"],
  [`${BASE}?pestana=corregir`, "Por corregir"],
  [`${BASE}/diagnostico`, "Prueba de entrada"],
  [`${BASE}/docente`, "Sala docente"],
  ["/pruebas", "Modo de pruebas"],
] as const;

export function Menu() {
  const ruta = usePathname();
  const busqueda = useSearchParams();
  const pestana = busqueda.has("sesion") ? "conversaciones" : busqueda.get("pestana");
  const dentro = PARTES.find(([href]) => href !== BASE && !href.includes("?") && ruta.startsWith(href));
  const [activa, nombreActiva] = dentro ?? PARTES.find(([href]) => href === `${BASE}?pestana=${pestana}`) ?? PARTES[0];
  const enlaces = PARTES.map(([href, nombre]) => (
    <Link key={href} href={href} aria-current={href === activa ? "page" : undefined}
      className={`inline-flex min-h-11 items-center rounded-full px-4 transition ${href === activa ? "bg-[#0061ff] text-white" : "text-[#00286b] hover:bg-white"}`}>
      {nombre}
    </Link>
  ));
  return (
    <>
      {/* En el celular va cerrado: nueve enlaces ocupan media pantalla. La key lo cierra al cambiar de parte. */}
      <details key={activa} className="grow basis-2/3 rounded-3xl bg-[#eef3fc] text-sm font-semibold sm:hidden">
        <summary className="cursor-pointer px-4 py-3 leading-5">Menú · {nombreActiva}</summary>
        <nav aria-label="Vistas" className="grid px-1 pb-1">{enlaces}</nav>
      </details>
      <nav aria-label="Vistas" className="hidden flex-wrap rounded-3xl bg-[#eef3fc] p-1 text-sm font-semibold sm:flex">{enlaces}</nav>
    </>
  );
}
