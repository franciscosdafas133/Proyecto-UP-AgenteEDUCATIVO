"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { AvatarEduka, LEMA, LogoUpHorizontal, NombreEduka } from "@/components/Marca";
import { correoUp } from "@/lib/correo";
import { avisoDeIngreso, urlCallback } from "@/lib/ingreso";

export default function FormularioIngreso({ errorInicial = null }: { errorInicial?: string | null }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [aviso, setAviso] = useState(() => avisoDeIngreso(errorInicial));
  const [modo, setModo] = useState<"google" | "clave" | null>(null);
  const enviando = modo !== null;

  useEffect(() => {
    const alVolver = (evento: PageTransitionEvent) => {
      if (evento.persisted) setModo(null);
    };
    window.addEventListener("pageshow", alVolver);
    return () => window.removeEventListener("pageshow", alVolver);
  }, []);

  const correoValido = () => {
    const limpio = email.trim();
    if (!correoUp(limpio)) {
      setAviso("Usa tu correo de la Universidad del Pacífico (@up.edu.pe o @alum.up.edu.pe).");
      return null;
    }
    return limpio;
  };

  const listo = () => {
    const limpio = correoValido();
    if (!limpio) return null;
    if (password.length < 8) {
      setAviso("La contraseña necesita al menos 8 caracteres.");
      return null;
    }
    return limpio;
  };

  const entrarGoogle = async () => {
    setModo("google");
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
        setModo(null);
        setAviso("No se pudo abrir el ingreso con Google. Intenta de nuevo.");
      }
    } catch {
      setModo(null);
      setAviso("No se pudo abrir el ingreso con Google. Intenta de nuevo.");
    }
  };

  const entrar = async (event: FormEvent) => {
    event.preventDefault();
    const limpio = listo();
    if (!limpio) return;
    setModo("clave");
    setAviso("");
    const supabase = createClient();
    try {
      const { data, error } = await supabase.auth.signInWithPassword({ email: limpio, password });
      if (error || !data.user) {
        setModo(null);
        setAviso("Correo o contraseña incorrectos.");
        return;
      }
      const { data: perfil } = await supabase
        .from("perfiles")
        .select("rol")
        .eq("user_id", data.user.id)
        .maybeSingle();
      router.push(perfil?.rol === "docente" ? "/docente" : "/");
      router.refresh();
    } catch {
      setModo(null);
      setAviso("No se pudo conectar. Intenta de nuevo.");
    }
  };

  const reenviar = async () => {
    const limpio = correoValido();
    if (!limpio) return;
    setModo("clave");
    setAviso("");
    const errorTemporal = "No se pudo reenviar la confirmación. Intenta de nuevo en unos minutos.";
    try {
      const respuesta = await fetch("/api/auth/reenviar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: limpio }),
      });
      if (respuesta.ok) {
        setAviso("Si la cuenta existe, reenviamos el correo de confirmación.");
      } else {
        setAviso(respuesta.status === 409 ? "La confirmación de correo no está activa." : errorTemporal);
      }
    } catch {
      setAviso(errorTemporal);
    } finally {
      setModo(null);
    }
  };

  return (
    <main className="relative mx-auto flex min-h-dvh max-w-md flex-col justify-center px-6">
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
      <div className="relative flex flex-col items-center text-center">
        <LogoUpHorizontal className="h-16" />
        <AvatarEduka className="mt-6 h-36 w-36 drop-shadow-[0_14px_24px_rgba(0,97,255,0.25)]" />
        <h1 className="mt-3">
          <NombreEduka className="h-12" />
        </h1>
        <p className="mt-2 text-sm font-medium text-[#0b2544] dark:text-[#c9d6ee]">{LEMA}</p>
      </div>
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
        {modo === "google" ? "Abriendo Google…" : "Entrar con Google"}
      </button>
      <p className="relative mt-3 text-center text-sm text-zinc-600 dark:text-zinc-400">
        Usa tu cuenta @alum.up.edu.pe o @up.edu.pe
      </p>
      {aviso && <p role="status" className="relative mt-4 rounded-xl border-l-2 border-[#0061ff] bg-[#0061ff]/5 px-3 py-2 text-sm text-zinc-700 dark:bg-[#0061ff]/10 dark:text-zinc-300">{aviso}</p>}
      <form onSubmit={entrar} className="relative mt-8 space-y-3">
        <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Cuentas de demostración</p>
        <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300" htmlFor="correo">Correo</label>
        <input
          id="correo"
          type="email"
          required
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="nombre@alum.up.edu.pe"
          className="w-full rounded-xl border-[1.5px] border-zinc-200 bg-white px-3 py-2.5 text-zinc-900 outline-none transition placeholder:text-zinc-400 focus:border-[#0061ff] focus:ring-4 focus:ring-[#0061ff]/15 dark:border-white/10 dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500"
        />
        <label className="block pt-2 text-sm font-medium text-zinc-700 dark:text-zinc-300" htmlFor="clave">Contraseña</label>
        <input
          id="clave"
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className="w-full rounded-xl border-[1.5px] border-zinc-200 bg-white px-3 py-2.5 text-zinc-900 outline-none transition placeholder:text-zinc-400 focus:border-[#0061ff] focus:ring-4 focus:ring-[#0061ff]/15 dark:border-white/10 dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500"
        />
        <button
          type="submit"
          disabled={enviando}
          className="!mt-6 w-full rounded-full bg-[#0061ff] px-3 py-2.5 font-medium text-white shadow-[0_8px_24px_-8px_rgba(0,97,255,0.6)] transition hover:bg-[#0050d4] disabled:opacity-60"
        >
          {modo === "clave" ? "Entrando…" : "Entrar"}
        </button>
        {process.env.NEXT_PUBLIC_CONFIRMAR_CORREO === "1" && (
          <button
            type="button"
            disabled={enviando}
            onClick={reenviar}
            className="w-full rounded-full px-3 py-2 text-sm text-zinc-500 transition hover:text-[#0061ff] disabled:opacity-60 dark:text-zinc-400"
          >
            Reenviar confirmación
          </button>
        )}
      </form>
    </main>
  );
}
