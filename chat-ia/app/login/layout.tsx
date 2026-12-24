import type { ReactNode } from "react";
import { AvatarEduka, LEMA, LogoUpHorizontal, NombreEduka } from "@/components/Marca";

// El mismo fondo y encabezado para el ingreso y el aviso (components/Consentimiento.tsx). El encabezado
// le deja sitio al aviso: el avatar se achica en pantallas bajas y más si hay un error; con el detalle abierto queda
// solo la marca, y en pantallas de menos de 37.5rem de alto, con el detalle abierto o con un error, no queda nada.
export default function MarcoIngreso({ children }: { children: ReactNode }) {
  return (
    <main className="group/marco relative mx-auto flex min-h-dvh max-w-md flex-col justify-center px-6 py-3">
      {/* Foto del campus, traslúcida, detrás de todo; el velo la funde con el fondo para que el formulario se lea. */}
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 -z-10 bg-[url('/campus-up.webp')] bg-cover bg-left opacity-60 dark:opacity-45"
      />
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 -z-10 bg-[radial-gradient(ellipse_32%_60%_at_50%_50%,_rgba(245,248,255,0.88)_30%,_transparent_100%)] dark:bg-[radial-gradient(ellipse_32%_60%_at_50%_50%,_rgba(10,20,40,0.88)_30%,_transparent_100%)]"
      />
      {/* Halo azul tenue, sin centro blanco: se funde con el fondo en ambos modos. */}
      <div
        aria-hidden
        className="pointer-events-none fixed inset-x-0 top-0 h-[28rem] bg-[radial-gradient(ellipse_60%_55%_at_50%_0%,_rgba(0,97,255,0.10)_0%,_transparent_100%)] dark:bg-[radial-gradient(ellipse_60%_55%_at_50%_0%,_rgba(0,97,255,0.22)_0%,_transparent_100%)]"
      />
      <div className="relative flex flex-col items-center text-center [@media(height<37.5rem)]:group-has-[details[open],[role=alert]]/marco:hidden">
        <LogoUpHorizontal className="h-16 group-has-open/marco:h-10" />
        <AvatarEduka className="mt-6 h-36 w-36 group-has-[details]/marco:h-[clamp(0px,calc(100dvh-35rem),9rem)] group-has-[[role=alert]]/marco:mt-[clamp(0px,calc(100dvh-44rem),1.5rem)] group-has-[[role=alert]]/marco:h-[clamp(0px,calc(100dvh-44rem),9rem)] group-has-open/marco:hidden drop-shadow-[0_14px_24px_rgba(0,97,255,0.25)]" />
        <h1 className="mt-3">
          <NombreEduka className="h-12 group-has-open/marco:h-8" />
        </h1>
        <p className="mt-2 text-sm font-medium group-has-open/marco:hidden text-[#0b2544] dark:text-[#c9d6ee]">{LEMA}</p>
      </div>
      {children}
    </main>
  );
}
