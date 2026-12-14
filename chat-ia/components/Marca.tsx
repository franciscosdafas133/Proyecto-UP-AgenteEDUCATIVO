import Image from "next/image";
import { LogoUp } from "./LogoUp";

// Marca del tutor: EDÜKA. El avatar es el logo en todas las vistas; el escudo de la
// Universidad del Pacífico queda como sello institucional («de la Universidad del Pacífico»).

export const LEMA = "Tu copiloto universitario. Aprende, aprueba, avanza.";

export function AvatarEduka({ className = "", alt = "" }: { className?: string; alt?: string }) {
  return (
    <Image
      src="/eduka-avatar.png"
      alt={alt}
      width={320}
      height={325}
      unoptimized
      className={`object-contain ${className}`}
    />
  );
}

// Wordmark EDÜKA. `tono` elige la tinta: "auto" sigue el modo claro/oscuro de la página;
// "claro" es para fondos navy fijos (el header del chat) y "navy" para fondos claros fijos
// (la sala del docente), que no cambian con el modo.
export function NombreEduka({ className = "", tono = "auto" }: { className?: string; tono?: "auto" | "claro" | "navy" }) {
  const comun = { width: 412, height: 118, unoptimized: true } as const;
  if (tono !== "auto") {
    const src = tono === "claro" ? "/eduka-marca-oscuro.png" : "/eduka-marca.png";
    return <Image {...comun} alt="EDÜKA" src={src} className={`w-auto object-contain ${className}`} />;
  }
  return (
    <>
      <Image {...comun} alt="EDÜKA" src="/eduka-marca.png" className={`w-auto object-contain dark:hidden ${className}`} />
      <Image {...comun} alt="EDÜKA" src="/eduka-marca-oscuro.png" className={`hidden w-auto object-contain dark:block ${className}`} />
    </>
  );
}

// Logo horizontal completo de la Universidad del Pacífico (escudo + nombre), sin fondo.
// `tono` elige la tinta: "auto" sigue el modo claro/oscuro de la página; "claro" es para
// fondos navy fijos (como la bienvenida del chat) y "navy" para fondos claros fijos.
export function LogoUpHorizontal({ className = "", tono = "auto" }: { className?: string; tono?: "auto" | "claro" | "navy" }) {
  const comun = { width: 470, height: 156, unoptimized: true } as const;
  if (tono !== "auto") {
    const src = tono === "claro" ? "/logo-up-horizontal-claro.png" : "/logo-up-horizontal.png";
    return <Image {...comun} alt="Universidad del Pacífico" src={src} className={`w-auto object-contain ${className}`} />;
  }
  return (
    <>
      <Image {...comun} alt="Universidad del Pacífico" src="/logo-up-horizontal.png" className={`w-auto object-contain dark:hidden ${className}`} />
      <Image {...comun} alt="Universidad del Pacífico" src="/logo-up-horizontal-claro.png" className={`hidden w-auto object-contain dark:block ${className}`} />
    </>
  );
}

// Sello institucional: escudo pequeño + «Universidad del Pacífico». Acompaña a la marca
// sin competir con ella.
export function SelloUp({ className = "", texto = "Universidad del Pacífico" }: { className?: string; texto?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-white p-0.5 shadow-sm ring-1 ring-black/5">
        <LogoUp className="h-full w-full" />
      </span>
      <span className="text-[11px] font-semibold uppercase tracking-[0.14em]" style={{ fontFamily: "var(--font-display)" }}>
        {texto}
      </span>
    </span>
  );
}
