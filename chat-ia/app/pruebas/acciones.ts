"use server";

import { cerrarPropia } from "@/lib/probador-servidor";

/** Solo cierra la sesión de quien llama, así que no pide permiso. */
export async function terminarPrueba() {
  await cerrarPropia();
}
