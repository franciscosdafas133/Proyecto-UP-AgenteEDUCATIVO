"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import MarcoIngreso from "@/app/login/layout";
import { TITULO } from "@/app/privacidad/politica";
import Terminos from "@/app/privacidad/terminos";
import { faltaAviso } from "@/lib/aviso-cliente";
import FormSalir from "./FormSalir";

// Si cambia lo que el alumno lee aquí, sube VERSION_AVISO (lib/perfil.ts).

const NO_SE_PUDO = "No se pudo registrar el aviso. Inténtalo de nuevo.";
const FOCO = "outline-none focus-visible:ring-2 focus-visible:ring-[#0061ff] dark:focus-visible:ring-[#67e7ff]";
// En el desplegable el foco va por dentro: por fuera lo cortaría el borde de la tarjeta.
const FOCO_DENTRO = `${FOCO} focus-visible:ring-inset`;
const FOCO_FUERA = `${FOCO} focus-visible:ring-offset-2 dark:focus-visible:ring-offset-[#111c35]`;

export default function Consentimiento() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const aceptar = async () => {
    setEnviando(true);
    setError("");
    try {
      const res = await fetch("/api/consentimiento", { method: "POST" });
      if (await faltaAviso(res)) return;
      if (!res.ok) {
        const datos: unknown = await res.json().catch(() => null);
        const texto = datos && typeof datos === "object" && "error" in datos && typeof datos.error === "string" ? datos.error : "";
        setError(texto || NO_SE_PUDO);
        return;
      }
      router.refresh();
    } catch {
      setError(NO_SE_PUDO);
    } finally {
      setEnviando(false);
    }
  };

  const salir = (
    <FormSalir>
      <button type="submit" className={`min-h-11 min-w-11 rounded-sm px-3 text-sm font-semibold text-[#0050d4] underline dark:text-[#67e7ff] ${FOCO_FUERA}`}>Salir</button>
    </FormSalir>
  );

  return (
    <MarcoIngreso>
      <section
        aria-labelledby="titulo-aviso"
        className="relative my-6 [@media(height<37.5rem)]:my-3 rounded-3xl border border-[#d4e1f7] bg-white px-5 pt-5 shadow-[0_18px_40px_-24px_rgba(0,40,107,0.45)] dark:border-white/10 dark:bg-[#111c35]"
      >
        <h2 id="titulo-aviso" className="text-center text-2xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
          Antes de empezar
        </h2>
        <p className="mt-1 text-balance text-center leading-6">Usamos tus datos para mejorar cada vez más nuestro servicio.</p>
        <details className="group mt-4 rounded-2xl border border-[#d4e1f7] bg-[#f5f8ff] dark:border-white/10 dark:bg-white/5">
          <summary className={`flex cursor-pointer list-none items-center justify-between gap-3 rounded-2xl px-4 py-3 font-semibold [&::-webkit-details-marker]:hidden ${FOCO_DENTRO}`}>
            {TITULO}
            <svg aria-hidden viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
              className="h-5 w-5 shrink-0 text-[#0061ff] transition-transform group-open:rotate-180 motion-reduce:transition-none dark:text-[#67e7ff]">
              <path d="m5 7.5 5 5 5-5" />
            </svg>
          </summary>
          {/* El detalle se desplaza aquí dentro: 28.5rem es lo que ocupa el resto de la pantalla con el desplegable abierto,
              36.5rem si además hay un error, y 21.75rem en pantallas bajas, donde el marco esconde su encabezado
              (app/login/layout.tsx). */}
          <div
            role="region"
            aria-label={TITULO}
            tabIndex={0}
            className={`scroll-thin max-h-[max(8rem,calc(100dvh-28.5rem))] [@media(height<37.5rem)]:max-h-[max(12.5rem,calc(100dvh-21.75rem))] [@media(height>=37.5rem)]:group-has-[[role=alert]]/marco:max-h-[max(8rem,calc(100dvh-36.5rem))] overflow-y-auto overscroll-contain rounded-b-2xl border-t border-[#d4e1f7] px-4 py-3 text-[0.6875rem] leading-4 dark:border-white/10 ${FOCO_DENTRO}`}
          >
            <Terminos nivel="h3" />
            <div className="mt-3 border-t border-[#d4e1f7] pt-1 text-center dark:border-white/10">{salir}</div>
          </div>
        </details>
        {/* No se queda fijo: si no hay espacio, la página se desplaza y nada tapa los términos. */}
        <div className="pb-5 pt-4 text-center">
          {error && (
            <div className="mb-3 rounded-xl border-l-2 border-[#0061ff] bg-[#0061ff]/5 px-3 py-2 text-left text-sm text-zinc-700 dark:bg-[#0061ff]/10 dark:text-zinc-300">
              <p role="alert">{error}</p>
              <div className="-ml-3">{salir}</div>
            </div>
          )}
          <p className="text-balance text-sm text-[#44608f] dark:text-zinc-400">Al aceptar, aceptas los términos y condiciones</p>
          <button
            type="button"
            onClick={aceptar}
            disabled={enviando}
            aria-busy={enviando}
            className={`mt-2 w-full rounded-full bg-[#0061ff] px-3 py-2.5 font-medium text-white shadow-[0_8px_24px_-8px_rgba(0,97,255,0.6)] transition hover:bg-[#0050d4] disabled:opacity-60 motion-reduce:transition-none ${FOCO_FUERA}`}
          >
            {enviando ? "Guardando…" : "Aceptar"}
          </button>
        </div>
      </section>
    </MarcoIngreso>
  );
}
