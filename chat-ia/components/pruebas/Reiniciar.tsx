"use client";

import { useState } from "react";
import FormCuenta from "./FormCuenta";

/** Pide confirmar y dice qué se borra. */
export default function Reiniciar({ cuenta, nombre }: { cuenta: string; nombre?: string }) {
  const [preguntar, setPreguntar] = useState(false);
  if (!preguntar) {
    return (
      <button type="button" onClick={() => setPreguntar(true)} className="min-h-11 w-full rounded-full border border-[#d4e1f7] px-4 text-sm font-semibold transition hover:border-[#b42318] hover:text-[#b42318]">
        {nombre ? "Reiniciar a este alumno" : "Reiniciar todas las pruebas"}
      </button>
    );
  }
  return (
    <div role="group" aria-label="Confirmar reinicio" className="rounded-2xl bg-[#fff4f2] p-4 text-sm leading-6 text-[#7a1a10]">
      <p role="alert">
        <strong>¿Borrar todo lo de {nombre ?? "los 6 alumnos"}?</strong> Se borran sus conversaciones, prácticas, quizzes, fotos,
        prueba de entrada y encuesta, también lo que otra persona esté probando con {nombre ? "esta cuenta" : "esas cuentas"}. No se puede deshacer.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <FormCuenta accion="/pruebas/reiniciar" cuenta={cuenta} className="min-h-11 rounded-full bg-[#b42318] px-5 font-semibold text-white hover:bg-[#8f1c13] disabled:opacity-60">
          Sí, borrar
        </FormCuenta>
        <button type="button" autoFocus onClick={() => setPreguntar(false)} className="min-h-11 rounded-full border border-[#e5b8b2] bg-white px-5 font-semibold">
          Cancelar
        </button>
      </div>
    </div>
  );
}
