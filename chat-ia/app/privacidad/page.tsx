import type { Metadata } from "next";
import Link from "next/link";
import { NombreEduka } from "@/components/Marca";
import { VERSION_AVISO } from "@/lib/perfil";
import { TITULO } from "./politica";
import Terminos from "./terminos";

export const metadata: Metadata = { title: `${TITULO} · EDÜKA` };

export default function PrivacidadPage() {
  return (
    <main className="mx-auto max-w-2xl px-5 py-8">
      <header className="flex items-center justify-between gap-4">
        <NombreEduka className="h-5" />
        <Link href="/" className="shrink-0 rounded-full bg-[#0061ff] px-4 py-2 text-sm font-semibold text-white hover:bg-[#0050d4]">
          Volver a EDÜKA
        </Link>
      </header>
      <h1 className="mt-6 text-2xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
        {TITULO}
      </h1>
      <p className="mt-1 text-sm text-[#44608f] dark:text-zinc-400">Versión del aviso: {VERSION_AVISO}</p>
      <div className="mt-4 text-xs leading-[1.125rem]">
        <Terminos nivel="h2" />
      </div>
    </main>
  );
}
