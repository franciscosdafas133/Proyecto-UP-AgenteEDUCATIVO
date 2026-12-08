import Link from "next/link";

// Nombre y código visibles. El correo no entra en este componente.
export function Identidad({ nombre, codigo, href }: { nombre: string; codigo: string; href?: string }) {
  const cuerpo = (
    <span className="block min-w-0">
      <span className="block truncate font-semibold">{nombre}</span>
      {codigo ? <span className="block text-xs tabular-nums tracking-wide text-[#44608f]">{codigo}</span> : null}
    </span>
  );
  if (!href) return cuerpo;
  return <Link href={href} className="hover:text-[#0061ff]">{cuerpo}</Link>;
}
