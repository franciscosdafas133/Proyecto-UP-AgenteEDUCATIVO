import Image from "next/image";

export function LogoUp({ className = "" }: { className?: string }) {
  return (
    <Image
      src="/logo-up.png"
      alt="Escudo de la Universidad del Pacífico"
      width={182}
      height={225}
      unoptimized
      className={`object-contain ${className}`}
    />
  );
}
