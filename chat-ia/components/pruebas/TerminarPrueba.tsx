"use client";

import { useEffect } from "react";
import { terminarPrueba } from "@/app/pruebas/acciones";

/** Tras «Salir» en una cuenta simulada, cierra también la de quien probaba: el siguiente en ese equipo no la hereda. */
export default function TerminarPrueba() {
  useEffect(() => {
    terminarPrueba().catch(() => {});
  }, []);
  return null;
}
