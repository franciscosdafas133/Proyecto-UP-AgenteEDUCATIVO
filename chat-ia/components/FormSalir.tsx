"use client";

import type { ReactNode } from "react";
import { limpiarDatosLocales } from "@/lib/conversaciones";

/** Cierra la sesión y antes borra del navegador las conversaciones guardadas («chat-ia:…»). */
export default function FormSalir({ children, alSalir }: { children: ReactNode; alSalir?: () => void }) {
  return (
    <form action="/auth/salir" method="post" onSubmit={() => {
      alSalir?.();
      const limpiar = () => {
        let almacenes: Array<Storage | null> = [];
        try {
          almacenes = [window.localStorage, window.sessionStorage];
        } catch {}
        limpiarDatosLocales(almacenes);
      };
      limpiar();
      // Cortar la respuesta en curso puede guardar la conversación otra vez: se limpia también al irse.
      window.addEventListener("pagehide", limpiar, { once: true });
    }}>
      {children}
    </form>
  );
}
