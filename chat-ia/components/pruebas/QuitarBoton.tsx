"use client";

import { useEffect } from "react";
import { quitarBoton } from "@/app/pruebas/acciones";

/** La cuenta ya no puede probar. La acción cambia las galletas, y Next vuelve a pedir la página con su layout: sin marca, va al inicio y sin botón. */
export default function QuitarBoton() {
  useEffect(() => {
    quitarBoton().catch(() => location.replace("/"));
  }, []);
  return null;
}
