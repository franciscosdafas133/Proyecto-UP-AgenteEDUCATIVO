"use client";

import { useRef, useState } from "react";
import { deshacerTrabajado, marcarTrabajado, porQueNoMarcar } from "@/app/docente/refuerzos";
import { FORMAS, type Marca } from "@/lib/refuerzos";

const boton = "min-h-11 w-full rounded-xl px-4 py-2 text-sm font-semibold transition disabled:opacity-60";

/** «Marcar como trabajado». `leida` es la última vez que se hizo, según la sala; si fue hoy, no se marca otra vez. */
export function Refuerzo({ seccion, tema, marca: leida, datosPrueba }: {
  /** Sin ella hay varias y falta elegir. */
  seccion?: string;
  tema: string;
  marca: Marca | null;
  /** La sala dice que «Datos de prueba» está encendido: no se marca. */
  datosPrueba: boolean;
}) {
  const [abierto, setAbierto] = useState(false);
  const [formas, setFormas] = useState<string[]>([]);
  const [aviso, setAviso] = useState("");
  const [pendiente, setPendiente] = useState(false);
  // Se muestra lo que respondió la acción, sin esperar a que se repinte la sala. Si la sala trae otra marca, manda esa.
  const [marca, setMarca] = useState(leida);
  const [previa, setPrevia] = useState(leida);
  if (leida?.id !== previa?.id || leida?.deHoy !== previa?.deHoy) {
    setPrevia(leida);
    setMarca(leida);
  }
  const [previosDatos, setPreviosDatos] = useState(datosPrueba);
  if (datosPrueba !== previosDatos) {
    setPreviosDatos(datosPrueba);
    setAviso("");
    if (datosPrueba) setAbierto(false);
  }
  const zona = useRef<HTMLDivElement>(null);

  // Sin useTransition: quedaría pendiente hasta que Next repinte la sala, y ese repintado a veces no termina.
  const enviar = async (accion: () => Promise<{ ok: boolean; mensaje?: string; marca?: Marca | null }>) => {
    setAviso("");
    setPendiente(true);
    const resultado = await accion().catch(() => ({ ok: false, mensaje: "No se pudo guardar el cambio. Inténtalo de nuevo.", marca: undefined }));
    setPendiente(false);
    if (!resultado.ok) setAviso(resultado.mensaje ?? "No se pudo guardar.");
    if (resultado.marca === undefined) return;
    setMarca(resultado.marca);
    setAbierto(false);
    setFormas([]);
    // El botón pulsado desaparece: el foco se queda en la tarjeta.
    zona.current?.focus();
  };

  const abrir = () => {
    if (!seccion) return setAviso("Elige una sección primero.");
    setAviso("");
    if (abierto || !datosPrueba) return setAbierto(!abierto);
    // Se pregunta otra vez: pueden haberse apagado sin que la sala terminara de repintarse.
    enviar(async () => {
      const mensaje = await porQueNoMarcar();
      setAbierto(!mensaje);
      return { ok: !mensaje, mensaje };
    });
  };

  return (
    <div ref={zona} tabIndex={-1} className="flex flex-col gap-2 text-sm outline-none">
      <div role="status">
        {marca && <p className="font-semibold">Trabajado el {marca.dia}</p>}
      </div>
      {marca?.deHoy && seccion && (
        <button type="button" disabled={pendiente} onClick={() => enviar(() => deshacerTrabajado(seccion, tema, marca.id))}
          className="min-h-11 self-start font-semibold text-[#67e7ff] underline disabled:opacity-60">
          Deshacer
        </button>
      )}
      {!marca?.deHoy && (
        <button type="button" aria-expanded={abierto} disabled={pendiente} onClick={abrir}
          className={`${boton} border border-white/30 text-white hover:bg-white/10`}>
          Marcar como trabajado
        </button>
      )}
      {!marca?.deHoy && abierto && seccion && (
        <fieldset disabled={pendiente}>
          <legend className="py-1 font-semibold">¿Cómo lo reforzaste?</legend>
          {FORMAS.map(([id, nombre]) => (
            <label key={id} className="flex min-h-11 items-center gap-2">
              <input type="checkbox" checked={formas.includes(id)} className="h-4 w-4"
                onChange={() => setFormas((antes) => antes.includes(id) ? antes.filter((otra) => otra !== id) : [...antes, id])} />
              {nombre}
            </label>
          ))}
          <button type="button" disabled={formas.length === 0} onClick={() => enviar(() => marcarTrabajado(seccion, tema, formas))}
            className={`${boton} mt-2 bg-white text-[#00286b] hover:bg-[#e7f0ff]`}>
            {pendiente ? "Guardando…" : "Guardar"}
          </button>
        </fieldset>
      )}
      <p role="alert">{aviso}</p>
    </div>
  );
}
