"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { correoUp } from "@/lib/correo";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [aviso, setAviso] = useState("");
  const [enviando, setEnviando] = useState(false);

  const listo = () => {
    const limpio = email.trim();
    if (!correoUp(limpio)) {
      setAviso("Usa tu correo de la Universidad del Pacífico (@up.edu.pe o @alum.up.edu.pe).");
      return null;
    }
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
      setAviso("Correo o contraseña incorrectos. Si aún no tienes cuenta, créala.");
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

  const crear = async () => {
    const limpio = listo();
    if (!limpio) return;
    setEnviando(true);
    setAviso("");
    const supabase = createClient();
    const { data, error } = await supabase.auth.signUp({ email: limpio, password });
    setEnviando(false);
    if (error) {
      setAviso(error.message);
      return;
    }
    if (data.session) {
      router.push("/");
      router.refresh();
      return;
    }
    if (process.env.NEXT_PUBLIC_CONFIRMAR_CORREO === "1") {
      setAviso("Revisa tu correo para confirmar la cuenta. Si no llega, reenvía el mensaje.");
      return;
    }
    setAviso("La cuenta quedó creada. Entra con tu correo y tu contraseña.");
  };

  const reenviar = async () => {
    const limpio = listo();
    if (!limpio) return;
    setEnviando(true);
    const respuesta = await fetch("/api/auth/reenviar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: limpio }),
    });
    setEnviando(false);
    setAviso(respuesta.ok
      ? "Si la cuenta existe, reenviamos el correo de confirmación."
      : "La confirmación de correo no está activa.");
  };

  return (
    <main className="relative mx-auto flex min-h-dvh max-w-md flex-col justify-center px-6">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-48 bg-[radial-gradient(ellipse_at_top,_#e7f0ff_0%,_transparent_70%)]"
      />
      <p
        className="relative text-xs font-semibold uppercase tracking-[0.14em] text-[#0061ff]"
        style={{ fontFamily: "var(--font-display)" }}
      >
        Universidad del Pacífico
      </p>
      <h1
        className="relative mt-2 text-4xl font-bold uppercase tracking-wide text-[#00286b]"
        style={{ fontFamily: "var(--font-display)" }}
      >
        Pluma Académica
      </h1>
      <p className="relative mt-2 text-sm text-[#44608f]">
        Entra con tu correo de la universidad y una contraseña. No se envía ningún enlace.
      </p>
      <form onSubmit={entrar} className="relative mt-8 space-y-3">
        <label className="block text-sm font-medium text-[#00286b]" htmlFor="correo">Correo</label>
        <input
          id="correo"
          type="email"
          required
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="nombre@alum.up.edu.pe"
          className="w-full rounded-xl border-[1.5px] border-[#d4e1f7] bg-white px-3 py-2.5 text-[#00286b] outline-none transition placeholder:text-[#44608f]/60 focus:border-[#0061ff] dark:border-[#2a3f66] dark:bg-[#122038]"
        />
        <label className="block text-sm font-medium text-[#00286b]" htmlFor="clave">Contraseña</label>
        <input
          id="clave"
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className="w-full rounded-xl border-[1.5px] border-[#d4e1f7] bg-white px-3 py-2.5 text-[#00286b] outline-none transition focus:border-[#0061ff] dark:border-[#2a3f66] dark:bg-[#122038]"
        />
        <button
          type="submit"
          disabled={enviando}
          className="w-full rounded-full bg-[#0061ff] px-3 py-2.5 font-medium text-white transition hover:bg-[#0050d4] disabled:opacity-60"
        >
          {enviando ? "Entrando…" : "Entrar"}
        </button>
        <button
          type="button"
          disabled={enviando}
          onClick={crear}
          className="w-full rounded-full border-[1.5px] border-[#d4e1f7] bg-white px-3 py-2.5 font-medium text-[#00286b] transition hover:bg-[#e7f0ff] disabled:opacity-60 dark:border-[#2a3f66] dark:bg-transparent"
        >
          Crear cuenta
        </button>
        {process.env.NEXT_PUBLIC_CONFIRMAR_CORREO === "1" && (
          <button
            type="button"
            disabled={enviando}
            onClick={reenviar}
            className="w-full rounded-full border-[1.5px] border-[#d4e1f7] px-3 py-2.5 disabled:opacity-60 dark:border-[#2a3f66]"
          >
            Reenviar confirmación
          </button>
        )}
      </form>
      {aviso && <p className="relative mt-4 text-sm text-[#44608f]">{aviso}</p>}
    </main>
  );
}
