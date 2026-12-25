import "server-only";
import { cache } from "react";
import type { TurnoEquipo } from "./desarrollador";
import { POR_PAGINA } from "./desarrollador";
import { paginar } from "./leer-sala";
import { createClient } from "./supabase/server";

// Todo se lee con la cuenta de quien mira, sin la clave del servidor: la base comprueba el permiso en cada lectura.

/** Está en la lista del equipo y esta sesión entró con Google. Si no se puede comprobar, no. */
export const esEquipo = cache(async (): Promise<boolean> => {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("es_equipo");
  if (error) console.error("desarrollador permiso", error.code);
  return !error && data === true;
});

// shortcut: se leen hasta 20 000 turnos en cada visita, porque el tema y las señales se calculan aquí a partir del
// texto. Cuando la página avise que llegó al tope, conviene guardar el tema y las señales en la base.
export async function leerTurnosEquipo(ensayos: boolean) {
  const supabase = await createClient();
  const pedir = (desde: number) => supabase.rpc("equipo_turnos", { p_ensayos: ensayos, p_desde: desde });
  return paginar<TurnoEquipo>(pedir, () => pedir(0));
}

/** Los turnos de una conversación. */
export async function leerHiloEquipo(sesion: string) {
  const supabase = await createClient();
  const pedir = (desde: number) => supabase.rpc("equipo_turnos", { p_sesion: sesion, p_desde: desde });
  return paginar<TurnoEquipo>(pedir, () => pedir(0));
}

type Respuesta<T> = PromiseLike<{ data: T[] | null; error: { code?: string } | null }>;

async function leer<T>(que: string, pedido: Respuesta<T>): Promise<T[] | null> {
  const { data, error } = await pedido;
  if (error) console.error(`desarrollador ${que}`, error.code);
  return error ? null : data ?? [];
}

/** Una página de una lista: pide una fila de más para saber si hay otra. */
async function leerPagina<T>(que: string, pagina: number, pedir: (tramo: { p_desde: number; p_limite: number }) => Respuesta<T>) {
  const filas = await leer(que, pedir({ p_desde: (pagina - 1) * POR_PAGINA, p_limite: POR_PAGINA + 1 }));
  return filas && { filas: filas.slice(0, POR_PAGINA), hayMas: filas.length > POR_PAGINA };
}

export async function leerMarcadas(pagina: number) {
  const supabase = await createClient();
  return leerPagina("marcadas", pagina, (tramo) => supabase.rpc("equipo_marcadas", tramo));
}

export async function leerPractica(ensayos: boolean, pagina: number) {
  const supabase = await createClient();
  return leerPagina("práctica", pagina, (tramo) => supabase.rpc("equipo_practica", { p_ensayos: ensayos, ...tramo }));
}

export async function leerQuizEquipo(ensayos: boolean, pagina: number) {
  const supabase = await createClient();
  return leerPagina("quiz", pagina, (tramo) => supabase.rpc("equipo_quiz", { p_ensayos: ensayos, ...tramo }));
}

export async function leerEncuesta() {
  const supabase = await createClient();
  return leer("encuesta", supabase.rpc("equipo_encuesta"));
}

export async function leerEntregas(ensayos: boolean) {
  const supabase = await createClient();
  return leer("entregas", supabase.rpc("equipo_entregas", { p_ensayos: ensayos }));
}
