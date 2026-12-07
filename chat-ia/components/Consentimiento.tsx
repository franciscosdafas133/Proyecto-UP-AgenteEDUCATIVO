"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { claveHistorial, limpiarHistorial } from "@/lib/conversaciones";

export default function Consentimiento({ usuarioId }: { usuarioId: string }) {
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

  const rechazar = () => {
    try {
      limpiarHistorial(localStorage, claveHistorial(usuarioId));
    } catch {
      /* el navegador puede negar el almacén */
    }
    const form = document.createElement("form");
    form.method = "post";
    form.action = "/auth/salir";
    document.body.append(form);
    form.submit();
  };

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Antes de empezar</h1>
      <p className="mt-4 text-sm leading-6 text-zinc-600 dark:text-zinc-300">
        Pluma envía tu pregunta a Google Vertex para responder con el material del curso.
        En la base se guarda el texto anonimizado, no una promesa de anonimato total.
        El docente puede leer estas conversaciones en su panel. El texto anonimizado se conserva.
        Este aviso es la versión 2026-12-02d. Si cambia, te lo volveremos a pedir.
      </p>
      <div className="mt-8 flex gap-3">
        <button
          onClick={aceptar}
          disabled={enviando}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-white disabled:opacity-60"
        >
          {enviando ? "Guardando…" : "Acepto"}
        </button>
        <button onClick={rechazar} className="rounded-xl border border-zinc-300 px-4 py-2">
          No acepto
        </button>
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </main>
  );
}
