"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { correoUp } from "@/lib/correo";

export default function FormularioDemo({ destino }: { destino: string }) {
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
    try {
      const { data, error } = await supabase.auth.signInWithPassword({ email: limpio, password });
      if (error || !data.user) {
        setEnviando(false);
        setAviso("Correo o contraseña incorrectos.");
        return;
      }
      const { data: perfil } = await supabase
        .from("perfiles")
        .select("rol")
        .eq("user_id", data.user.id)
        .maybeSingle();
      router.push(perfil?.rol === "docente" ? "/docente" : destino);
      router.refresh();
    } catch {
      setEnviando(false);
      setAviso("No se pudo conectar. Intenta de nuevo.");
    }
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
      // 204 y no «ok»: una redirección al ingreso también llega como 200.
      if (respuesta.status === 204) {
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
    <>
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
    </>
  );
}
