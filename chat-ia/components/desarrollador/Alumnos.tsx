"use client";

import Link from "next/link";
import { useState } from "react";
import { normalizar } from "@/lib/temas";

export type AlumnoVisible = { clave: string; nombre: string; correo: string | null; href: string | null; actividad: string; conteos: string | null };

// La búsqueda se queda en el navegador: así no se pierde al actualizarse la página ni pasa un nombre a la dirección.
export function Alumnos({ filas, ensayos, ocultos }: { filas: AlumnoVisible[]; ensayos: boolean; ocultos: boolean }) {
  const [busqueda, setBusqueda] = useState("");
  const buscado = normalizar(busqueda);
  const visibles = filas.filter(({ nombre, correo }) => normalizar(`${nombre} ${correo ?? ""}`).includes(buscado));
  // Sin enlace: está en la lista de una sección y todavía no entra.
  const contar = (conCuenta: boolean) => {
    const total = filas.filter(({ href }) => (href !== null) === conCuenta).length;
    return { total, texto: `${buscado ? `${visibles.filter(({ href }) => (href !== null) === conCuenta).length} de ` : ""}${total}` };
  };
  const [cuentas, faltan] = [contar(true), contar(false)];
  return (
    <>
      <label className="block text-sm text-[#44608f]">
        {ocultos ? "Buscar por número" : "Buscar por nombre, código o correo"}
        <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} autoComplete="off"
          className="mt-1 block h-11 w-full rounded-xl border border-[#d4e1f7] bg-white px-3 text-base text-[#00286b] sm:max-w-sm sm:text-sm" />
      </label>
      <p role="status" className="mt-4 text-sm text-[#44608f]">
        {cuentas.texto} {!ensayos ? "con cuenta" : cuentas.total === 1 ? "cuenta" : "cuentas"}{faltan.total > 0 && ` · ${faltan.texto} por entrar`}
      </p>
      <ul className="divide-y divide-[#eef3fc]">
        {visibles.map((fila) => {
          const contenido = (
            <>
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="min-w-0 break-words font-semibold">{fila.nombre}</span>
                <span className="text-xs text-[#44608f]">{fila.actividad}</span>
              </span>
              {fila.conteos && <span className="mt-1 block text-sm leading-6 text-[#44608f]">{fila.conteos}</span>}
            </>
          );
          return (
            <li key={fila.clave} className="py-2 first:pt-0 last:pb-0">
              {fila.href ? <Link href={fila.href} className="-mx-2 block min-h-11 rounded-xl px-2 py-2 hover:bg-[#f5f8ff]">{contenido}</Link>
                : <span className="block py-2">{contenido}</span>}
            </li>
          );
        })}
      </ul>
    </>
  );
}
