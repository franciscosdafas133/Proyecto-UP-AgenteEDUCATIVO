"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TITULO } from "@/app/privacidad/politica";
import { createClient } from "@/lib/supabase/client";
import { avisoDeIngreso, urlCallback } from "@/lib/ingreso";

export default function FormularioIngreso({ errorInicial = null }: { errorInicial?: string | null }) {
  const [aviso, setAviso] = useState(() => avisoDeIngreso(errorInicial));
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    const alVolver = (evento: PageTransitionEvent) => {
      if (evento.persisted) setEnviando(false);
    };
    window.addEventListener("pageshow", alVolver);
    return () => window.removeEventListener("pageshow", alVolver);
  }, []);

  const entrarGoogle = async () => {
    setEnviando(true);
    setAviso("");
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: urlCallback(window.location.origin),
          queryParams: { prompt: "select_account" },
        },
      });
      if (error) {
        setEnviando(false);
        setAviso("No se pudo abrir el ingreso con Google. Intenta de nuevo.");
      }
    } catch {
      setEnviando(false);
      setAviso("No se pudo abrir el ingreso con Google. Intenta de nuevo.");
    }
  };

  return (
    <>
      <button
        type="button"
        disabled={enviando}
        onClick={entrarGoogle}
        className="relative mt-10 flex w-full items-center justify-center gap-3 rounded-full border-[1.5px] border-zinc-200 bg-white px-3 py-2.5 font-medium text-zinc-800 shadow-[0_8px_24px_-12px_rgba(0,0,0,0.35)] transition hover:border-[#0061ff] disabled:opacity-60 dark:border-white/10 dark:bg-white/[0.06] dark:text-zinc-100"
      >
        <svg aria-hidden viewBox="0 0 24 24" className="h-5 w-5">
          <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z" />
          <path fill="#34A853" d="M12 24c3.2 0 5.9-1.1 7.9-2.9l-3.9-3c-1.1.7-2.4 1.2-4 1.2-3.1 0-5.7-2.1-6.6-4.9H1.4v3.1C3.4 21.3 7.4 24 12 24z" />
          <path fill="#FBBC05" d="M5.4 14.4c-.2-.7-.4-1.5-.4-2.4s.1-1.6.4-2.4V6.5H1.4C.5 8.2 0 10.1 0 12s.5 3.8 1.4 5.5l4-3.1z" />
          <path fill="#EA4335" d="M12 4.8c1.7 0 3.3.6 4.5 1.7l3.4-3.4C17.9 1.2 15.2 0 12 0 7.4 0 3.4 2.7 1.4 6.5l4 3.1C6.3 6.8 8.9 4.8 12 4.8z" />
        </svg>
        {enviando ? "Abriendo Google…" : "Entrar con Google"}
      </button>
      <p className="relative mt-3 text-center text-sm text-[#0b2544] dark:text-[#c9d6ee]">
        Usa tu cuenta @alum.up.edu.pe o @up.edu.pe
      </p>
      <p className="relative mt-3 text-center text-sm">
        <Link href="/privacidad" className="inline-block rounded-full bg-white/85 px-3 py-1 font-semibold text-[#0050d4] underline dark:bg-[#0a1428]/70 dark:text-[#67e7ff]">
          {TITULO}
        </Link>
      </p>
      {aviso && <p role="status" className="relative mt-4 rounded-xl border-l-2 border-[#0061ff] bg-[#0061ff]/5 px-3 py-2 text-sm text-zinc-700 dark:bg-[#0061ff]/10 dark:text-zinc-300">{aviso}</p>}
    </>
  );
}
