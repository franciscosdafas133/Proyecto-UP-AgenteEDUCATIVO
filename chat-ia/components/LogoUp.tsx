import Image from "next/image";

export function LogoUp({ className = "" }: { className?: string }) {
  return <Image src="/logo-up.png" alt="" width={182} height={225} className={`object-contain ${className}`} />;
}
