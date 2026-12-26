"use client";

import { useEffect, useState, type ReactNode } from "react";
import { limpiarDatosLocales } from "@/lib/conversaciones";
import { useFechaElegida } from "./FechaPrueba";

function limpiar() {
  let almacenes: Array<Storage | null> = [];
  try {
    almacenes = [window.localStorage, window.sessionStorage];
  } catch {}
  limpiarDatosLocales(almacenes);
}

/** Un botón que cambia de cuenta o reinicia. Antes borra del navegador las conversaciones guardadas, igual que «Salir». */
export default function FormCuenta({ accion = "/pruebas/cuenta", cuenta, className, children }: {
  accion?: string; cuenta: string; className: string; children: ReactNode;
}) {
  const [enviando, setEnviando] = useState(false);
  const fecha = useFechaElegida();
  useEffect(() => {
    // Al volver con «Atrás», la página puede reaparecer tal como quedó.
    const volver = () => setEnviando(false);
    window.addEventListener("pageshow", volver);
    return () => window.removeEventListener("pageshow", volver);
  }, []);
  return (
    <form action={accion} method="post" onSubmit={() => {
      setEnviando(true);
      limpiar();
      // Cortar la respuesta en curso puede guardar la conversación otra vez: se limpia también al irse.
      window.addEventListener("pagehide", limpiar, { once: true });
    }}>
      <input type="hidden" name="cuenta" value={cuenta} />
      {accion === "/pruebas/cuenta" && fecha !== undefined && <input type="hidden" name="fecha" value={fecha} />}
      <button type="submit" disabled={enviando} className={className}>{enviando ? "Un momento…" : children}</button>
    </form>
  );
}
