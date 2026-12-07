"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

const NO_SE_PUDO = "No se pudo registrar el aviso. Inténtalo de nuevo.";

export default function Consentimiento() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const aceptar = async () => {
    setEnviando(true);
    setError("");
    try {
      const res = await fetch("/api/consentimiento", { method: "POST" });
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

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6">
      <p className="text-base leading-7">Usamos tus datos para mejorar el servicio.</p>
      <div className="mt-6">
        <button
          onClick={aceptar}
          disabled={enviando}
          aria-busy={enviando}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-white disabled:opacity-60"
        >
          Aceptar
        </button>
      </div>
      {error && <p role="alert" className="mt-3 text-sm text-red-600">{error}</p>}
    </main>
  );
}
