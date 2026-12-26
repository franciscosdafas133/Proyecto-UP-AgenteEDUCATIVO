"use server";

import { cerrarPropia, marcarBoton } from "@/lib/probador-servidor";

/** Solo cierra la sesión de quien llama, así que no pide permiso. */
export async function terminarPrueba() {
  await cerrarPropia();
}

/** Solo quita el botón «Modo de pruebas» de este navegador. */
export async function quitarBoton() {
  await marcarBoton(false);
}
