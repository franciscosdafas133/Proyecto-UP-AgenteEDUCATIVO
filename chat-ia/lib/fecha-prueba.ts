import "server-only";
import { cookies } from "next/headers";
import { fechaPruebaValida, hoy } from "./calendario";
import { GALLETA_FECHA } from "./probador";

type PerfilFecha = { es_demo?: boolean | null } | null | undefined;
export type TurnoPrueba = { cuenta_prueba: boolean; fecha_prueba?: string };

/** Fecha elegida en /pruebas (AAAA-MM-DD) si está en la cookie y dentro del rango; si no, null. */
export async function leerFechaPrueba(): Promise<string | null> {
  try {
    return fechaPruebaValida((await cookies()).get(GALLETA_FECHA)?.value);
  } catch {
    return null;
  }
}

/** Fecha del turno en Lima (AAAA-MM-DD): la de la cookie solo si la cuenta es de demostración; si no, hoy(). */
export async function fechaDelTurno(perfil: PerfilFecha): Promise<string> {
  if (perfil?.es_demo === true) {
    const elegida = await leerFechaPrueba();
    if (elegida) return elegida;
  }
  return hoy();
}

/** Campos de fecha que el servidor web envía al motor Python: siempre desde la base y la cookie. */
export async function turnoPrueba(perfil: PerfilFecha): Promise<TurnoPrueba> {
  if (perfil?.es_demo !== true) return { cuenta_prueba: false };
  const fecha = await leerFechaPrueba();
  return fecha ? { cuenta_prueba: true, fecha_prueba: fecha } : { cuenta_prueba: true };
}
