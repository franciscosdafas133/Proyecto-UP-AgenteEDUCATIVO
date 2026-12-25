"use client";

import { useEffect } from "react";
import { quitarBoton } from "@/app/pruebas/acciones";

/** La cuenta ya no puede probar. Carga el inicio entero: un redirect no vuelve a pintar el layout, donde está el botón. */
export default function QuitarBoton() {
  useEffect(() => {
    quitarBoton().catch(() => {}).finally(() => location.replace("/"));
  }, []);
  return null;
}
