"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { LogoUp } from "@/components/LogoUp";
import { correoUp } from "@/lib/correo";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [aviso, setAviso] = useState("");
  const [enviando, setEnviando] = useState(false);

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

  const entrar = async (event: FormEvent) => {
    event.preventDefault();
    const limpio = listo();
    if (!limpio) return;
    setEnviando(true);
    setAviso("");
    const supabase = createClient();
    const { data, error } = await supabase.auth.signInWithPassword({ email: limpio, password });
    setEnviando(false);
    if (error || !data.user) {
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
  };

  const reenviar = async () => {
    const limpio = correoValido();
    if (!limpio) return;
    setEnviando(true);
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
      setEnviando(false);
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
      <LogoUp className="relative h-28 w-28" />
      <p
        className="relative mt-4 text-xs font-semibold uppercase tracking-[0.14em] text-[#0061ff]"
        style={{ fontFamily: "var(--font-display)" }}
      >
        Universidad del Pacífico
      </p>
      <h1
        className="relative mt-2 text-4xl font-bold uppercase tracking-wide text-[#0b1a33] dark:text-[#f1f5fd]"
        style={{ fontFamily: "var(--font-display)" }}
      >
        Agente AI Tutor
      </h1>
      <div aria-hidden className="relative mt-4 h-[3px] w-12 rounded-full bg-[#0061ff]" />
      <form onSubmit={entrar} className="relative mt-10 space-y-3">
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
          {enviando ? "Entrando…" : "Entrar"}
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
      {aviso && <p role="status" className="relative mt-4 rounded-xl border-l-2 border-[#0061ff] bg-[#0061ff]/5 px-3 py-2 text-sm text-zinc-700 dark:bg-[#0061ff]/10 dark:text-zinc-300">{aviso}</p>}
    </main>
  );
}
