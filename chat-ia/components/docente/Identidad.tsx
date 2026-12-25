import Link from "next/link";
import type { IdentidadAlumno } from "@/lib/alias";

// Nombre y código visibles. El correo solo llega aquí si hace falta para saber quién es.
export function Identidad({ nombre, detalle, demo, href }: Omit<IdentidadAlumno, "id"> & { href?: string }) {
  const cuerpo = (
    <span className="block min-w-0">
      <span className="block [overflow-wrap:anywhere] font-semibold">
        {demo ? `${nombre} ` : nombre}
        {demo && <span className="inline-block rounded-md bg-[#eef3fc] px-1.5 align-middle text-xs font-semibold text-[#44608f]">demo</span>}
      </span>
      {detalle ? <span className="block [overflow-wrap:anywhere] text-xs tabular-nums tracking-wide text-[#44608f]">{detalle}</span> : null}
    </span>
  );
  if (!href) return cuerpo;
  return <Link href={href} className="hover:text-[#0061ff]">{cuerpo}</Link>;
}
