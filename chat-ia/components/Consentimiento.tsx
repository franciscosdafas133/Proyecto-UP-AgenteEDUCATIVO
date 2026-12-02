"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export default function Consentimiento() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const aceptar = async () => {
    setEnviando(true);
    setError("");
    const res = await fetch("/api/consentimiento", { method: "POST" });
    setEnviando(false);
    if (!res.ok) {
      setError("No se pudo registrar el aviso. Inténtalo de nuevo.");
      return;
    }
    router.refresh();
  };

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Antes de empezar</h1>
      <p className="mt-4 text-sm leading-6 text-zinc-600 dark:text-zinc-300">
        Pluma guarda lo que escribes y lo que responde, sin tu correo ni tu código, para ver qué temas
        cuestan más y mejorar el curso. El texto se borra al cerrar el semestre. Las etiquetas de tema
        y de error se conservan, sin identificarte.
      </p>
      <button
        onClick={aceptar}
        disabled={enviando}
        className="mt-8 rounded-xl bg-indigo-600 px-4 py-2 text-white disabled:opacity-60"
      >
        {enviando ? "Guardando…" : "Entiendo y quiero continuar"}
      </button>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </main>
  );
}
