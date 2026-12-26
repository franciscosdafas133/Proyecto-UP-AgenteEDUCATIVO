"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useState, type FormEvent } from "react";
import { marcar } from "@/app/desarrollador/acciones";
import { CAUSAS, MAX_NOTA, type Marca } from "@/lib/desarrollador";

const campo = "mt-1 block w-full rounded-xl border border-[#d4e1f7] bg-white px-3 py-2 text-sm text-[#00286b]";
const AVISO = {
  reposo: "",
  guardando: "Guardando…",
  guardado: "Guardado.",
  quitada: "Marca quitada.",
  error: "No se pudo guardar. Intenta de nuevo.",
} as const;
const nombreMarca = ({ causa, resuelta }: Marca) => `${resuelta ? "Resuelto" : "Por corregir"}: ${CAUSAS[causa] ?? causa}`;

// Marca una respuesta del tutor «Por corregir», con su causa y una nota, o cambia la marca que ya tiene.
export function Marcar({ turnoId, marca, conNota = false }: { turnoId: string; marca: Marca | null; conNota?: boolean }) {
  const router = useRouter();
  const id = useId();
  const [causa, setCausa] = useState(marca?.causa ?? "tutor");
  const [nota, setNota] = useState(marca?.nota ?? "");
  const [resuelta, setResuelta] = useState(marca?.resuelta ?? false);
  const [fase, setFase] = useState<keyof typeof AVISO>("reposo");
  const [abierto, setAbierto] = useState(false);
  const guardando = fase === "guardando";
  // La marca de la que partió este formulario: la que llegó o la última que guardé, porque la página nueva a veces no llega.
  const [guardada, setGuardada] = useState(marca);
  // La que puso otra persona mientras yo escribía (null: la quitó). Hasta que decida, no se toca lo escrito.
  const [ajena, setAjena] = useState<Marca | null>();
  const actual = ajena === undefined ? guardada : ajena;
  const tocado = causa !== (guardada?.causa ?? "tutor") || nota.trim() !== (guardada?.nota ?? "").trim() || resuelta !== (guardada?.resuelta ?? false);

  const aplicar = (nueva: Marca | null) => {
    setGuardada(nueva);
    setAjena(undefined);
    setCausa(nueva?.causa ?? "tutor");
    setNota(nueva?.nota ?? "");
    setResuelta(nueva?.resuelta ?? false);
  };

  const servidor = JSON.stringify(marca);
  const [servidorVisto, setServidorVisto] = useState(servidor);
  if (servidor !== servidorVisto) {
    setServidorVisto(servidor);
    if (servidor === JSON.stringify(guardada)) setAjena(undefined);
    else if (tocado || guardando) setAjena(marca);
    else {
      aplicar(marca);
      setFase("reposo");
    }
  }

  const enviar = async (nueva: string) => {
    if (guardando) return;
    setFase("guardando");
    let respuesta: Awaited<ReturnType<typeof marcar>> = { ok: false };
    try {
      const datos = new FormData();
      datos.set("turno", turnoId);
      datos.set("antes", JSON.stringify(actual));
      datos.set("causa", nueva);
      datos.set("nota", nota);
      datos.set("resuelta", resuelta ? "1" : "");
      // Si se corta la red, lo escrito sigue en el formulario.
      respuesta = await marcar(datos);
    } catch {
      respuesta = { ok: false };
    }
    if (respuesta.ok) {
      setFase(nueva ? "guardado" : "quitada");
      if (nueva) {
        setGuardada({ causa: nueva, nota: nota.trim(), resuelta });
        setAjena(undefined);
      } else aplicar(null);
    } else if (respuesta.actual !== undefined) {
      setFase("reposo");
      setAjena(respuesta.actual);
    } else setFase("error");
  };

  // Con otro formulario a medias no se vuelve a pintar: si su marca ya no va en la lista, se perdería lo escrito.
  // Al terminar con él, Actualizar pone la página al día.
  useEffect(() => {
    if ((fase === "guardado" || fase === "quitada") && !document.querySelector("[data-sin-guardar]")) router.refresh();
  }, [fase, router]);

  const secundario = "min-h-11 rounded-xl border border-[#d4e1f7] px-4 font-semibold hover:border-[#0061ff] disabled:opacity-60";
  return (
    <>
      {/* Abierto, la nota ya está en su campo. */}
      {conNota && !abierto && actual?.nota && <p className="whitespace-pre-wrap break-words text-sm leading-6"><b>Nota:</b> {actual.nota}</p>}
      <details onToggle={(e) => setAbierto(e.currentTarget.open)} data-sin-guardar={tocado || guardando || ajena !== undefined ? "" : undefined} className="rounded-2xl border border-[#d4e1f7] bg-white px-4 text-sm text-[#00286b]">
        <summary className="cursor-pointer py-3 font-semibold leading-6 text-[#0061ff]">{actual ? nombreMarca(actual) : "Marcar por corregir"}</summary>
        <form className="space-y-3 pb-3" onSubmit={(evento: FormEvent) => { evento.preventDefault(); void enviar(causa); }}>
          {ajena !== undefined && (
            <div role="alert" className="rounded-xl bg-[#fff7ed] px-3 py-2 leading-6 text-[#9a3412]">
              <p>Otra persona {ajena ? "cambió" : "quitó"} esta marca mientras la tenías abierta. Lo tuyo no se ha guardado.</p>
              {ajena && <p className="whitespace-pre-wrap break-words"><b>{nombreMarca(ajena)}.</b> {ajena.nota ? `Nota: ${ajena.nota}` : "Sin nota."}</p>}
            </div>
          )}
          <div>
            <label htmlFor={`${id}-causa`}>Causa</label>
            <span className="relative mt-1 block">
              <select
                id={`${id}-causa`}
                value={causa}
                onChange={(e) => setCausa(e.target.value)}
                className="block h-11 w-full appearance-none rounded-xl border border-[#d4e1f7] bg-white pl-3 pr-9 text-sm text-[#00286b]"
              >
                {Object.entries(CAUSAS).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
              </select>
              <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#44608f]">
                <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
          </div>
          <div>
            <label htmlFor={`${id}-nota`}>Nota</label>
            <textarea id={`${id}-nota`} value={nota} onChange={(e) => setNota(e.target.value)} rows={3} maxLength={MAX_NOTA} className={campo} />
          </div>
          <label className="flex min-h-11 items-center gap-2">
            <input type="checkbox" checked={resuelta} onChange={(e) => setResuelta(e.target.checked)} className="h-4 w-4" />
            Ya se resolvió
          </label>
          <div className="flex flex-wrap items-center gap-3">
            <button type="submit" disabled={guardando} className="min-h-11 rounded-xl bg-[#0061ff] px-4 font-semibold text-white hover:bg-[#0050d4] disabled:opacity-60">
              {ajena === undefined ? "Guardar" : "Guardar la mía"}
            </button>
            {(tocado || ajena !== undefined) && (
              <button type="button" disabled={guardando} onClick={() => { aplicar(actual); setFase("reposo"); }} className={secundario}>
                {ajena === undefined ? "Descartar cambios" : "Descartar la mía"}
              </button>
            )}
            {actual && <button type="button" disabled={guardando} onClick={() => void enviar("")} className={secundario}>Quitar la marca</button>}
            {/* «Guardado.» deja de ser cierto en cuanto se vuelve a editar. */}
            <span role="status" className="text-xs text-[#44608f]">{tocado && fase === "guardado" ? "" : AVISO[fase]}</span>
          </div>
        </form>
      </details>
    </>
  );
}
