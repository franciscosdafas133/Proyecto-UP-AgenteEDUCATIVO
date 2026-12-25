import "server-only";
import { cookies } from "next/headers";
import { cache } from "react";
import type { DetalleAlumno, FilaAlumno, Inicio, Nombres, TurnoEquipo } from "./desarrollador";
import { POR_PAGINA, quienEs } from "./desarrollador";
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

export const COOKIE_OCULTAR = "eduka_ocultar_nombres";
export const nombresOcultos = cache(async () => (await cookies()).get(COOKIE_OCULTAR)?.value === "1");

// Ocultos, el nombre, el código y el correo se quitan aquí: ninguna pantalla los recibe.
const tapar = <T extends { nombre: string | null; codigo: string | null; correo: string | null }>(fila: T, ocultos: boolean): T =>
  ocultos ? { ...fila, nombre: null, codigo: null, correo: null } : fila;

/** Todas las cuentas, la de actividad más reciente primero. */
export const leerAlumnos = cache(async (): Promise<FilaAlumno[] | null> => {
  const supabase = await createClient();
  const [filas, ocultos] = await Promise.all([leer("alumnos", supabase.rpc("centro_alumnos")), nombresOcultos()]);
  return filas && filas.map((fila) => tapar(fila, ocultos));
});

/** Para poner nombre a cada número. Si falla la lectura, quedan los números. */
export async function leerNombres(): Promise<Nombres> {
  if (await nombresOcultos()) return new Map();
  return new Map((await leerAlumnos() ?? []).flatMap((fila) => {
    const visible = quienEs(fila);
    return fila.alumno !== null && visible ? [[fila.alumno, visible] as const] : [];
  }));
}

/** Undefined si falla la lectura; null si ese número no existe. */
export async function leerAlumno(alumno: number): Promise<DetalleAlumno | null | undefined> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("centro_alumno", { p_alumno: alumno });
  if (error) {
    console.error("desarrollador alumno", error.code);
    return undefined;
  }
  return data ? tapar(data as unknown as DetalleAlumno, await nombresOcultos()) : null;
}

export async function leerInicio(ensayos: boolean): Promise<Inicio | null> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("centro_inicio", { p_ensayos: ensayos });
  if (error) console.error("desarrollador inicio", error.code);
  return error ? null : data as unknown as Inicio;
}

/** De centro_pulso(), la huella de esos mensajes y la de sus señales (pulgares, errores y marcas). Undefined si falla la lectura. */
export async function leerPulsoMensajes(ensayos: boolean): Promise<string | undefined> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("centro_pulso");
  if (error) console.error("desarrollador pulso", error.code);
  if (error) return undefined;
  const [reales, deEnsayo, senales] = data.split(" ");
  return `${ensayos ? deEnsayo : reales} ${senales}`;
}

// shortcut: se leen hasta 20 000 turnos en cada visita, porque el tema y las señales se calculan aquí a partir del
// texto. Cuando la página avise que llegó al tope, conviene guardar el tema y las señales en la base.
export async function leerTurnosEquipo(ensayos: boolean) {
  const supabase = await createClient();
  const pedir = (desde: number) => supabase.rpc("centro_turnos", { p_ensayos: ensayos, p_desde: desde });
  return paginar<TurnoEquipo>(pedir, () => pedir(0));
}

/** Los turnos de una conversación. */
export async function leerHiloEquipo(sesion: string) {
  const supabase = await createClient();
  const pedir = (desde: number) => supabase.rpc("centro_turnos", { p_sesion: sesion, p_desde: desde });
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

export async function leerMarcadas(ensayos: boolean, resueltas: boolean, pagina: number) {
  const supabase = await createClient();
  return leerPagina("marcadas", pagina, (tramo) => supabase.rpc("centro_marcadas", { p_ensayos: ensayos, p_resueltas: resueltas, ...tramo }));
}

export async function leerPractica(ensayos: boolean, pagina: number) {
  const supabase = await createClient();
  return leerPagina("práctica", pagina, (tramo) => supabase.rpc("equipo_practica", { p_ensayos: ensayos, ...tramo }));
}

export async function leerQuizEquipo(ensayos: boolean, pagina: number) {
  const supabase = await createClient();
  return leerPagina("quiz", pagina, (tramo) => supabase.rpc("equipo_quiz", { p_ensayos: ensayos, ...tramo }));
}

export async function leerEncuesta(ensayos: boolean) {
  const supabase = await createClient();
  return leer("encuesta", supabase.rpc("centro_encuesta", { p_ensayos: ensayos }));
}

export async function leerEntregas(ensayos: boolean) {
  const supabase = await createClient();
  return leer("entregas", supabase.rpc("equipo_entregas", { p_ensayos: ensayos }));
}
