import { cache } from "react";
import { docenteActual } from "./leer-sala";
import { crearServicio } from "./supabase/servicio";

/** `alumno` es el id de su cuenta: lo único de él que va en una dirección. */
export type Alias = { correo: string; alumno: string | null; nombre: string | null; codigo: string | null; demo: boolean };
/** `detalle`: su código. Si no tiene y otro se llama igual, su correo. */
export type IdentidadAlumno = { id: string; nombre: string; detalle: string; demo: boolean };
export type Directorio = Record<string, IdentidadAlumno>;

export function esIdAlumno(valor: string | undefined): valor is string {
  return !!valor && /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(valor);
}

/** Si no se pudieron leer los nombres, sale el correo: nunca un nombre inventado. */
export function presentar(directorio: Directorio, correo: string): IdentidadAlumno {
  return directorio[correo.trim().toLowerCase()] ?? { id: "", nombre: correo, detalle: "", demo: false };
}

const SIN_CLAVE = { data: null, error: { code: "falta la clave del servidor" } };
// Aún no está en database.types.ts.
type ConNombres = { rpc(nombre: "sala_docente_nombres", datos: { p_docente: string; p_correos: string[]; p_seccion?: string }): PromiseLike<{
  data: Alias[] | null; error: { code?: string } | null;
}> };

/** Los nombres que ve la docente de la sesión. Con `deQuien`, los de esa docente, para el equipo: solo tras comprobar `esEquipo()`. */
export const cargarAlias = cache(async (correos: string[], seccion?: string, deQuien?: string): Promise<Alias[]> => {
  const unicos = [...new Set(correos.map((correo) => correo.trim().toLowerCase()).filter((correo) => correo.includes("@")))];
  const docente = deQuien ?? await docenteActual();
  if (unicos.length === 0 || !docente) return [];
  const { data, error } = await (crearServicio() as ConNombres | null)?.rpc("sala_docente_nombres", {
    p_docente: docente, p_correos: unicos, ...(seccion ? { p_seccion: seccion } : {}),
  }) ?? SIN_CLAVE;
  if (error) console.error("nombres alumnos", error.code);
  return data ?? [];
});

export function directorioDe(alias: Alias[]): Directorio {
  const nombreDe = (fila: Alias) => fila.nombre ?? fila.correo;
  const veces = new Map<string, number>();
  for (const fila of alias) veces.set(nombreDe(fila).toLowerCase(), (veces.get(nombreDe(fila).toLowerCase()) ?? 0) + 1);
  return Object.fromEntries(alias.map((fila) => [fila.correo, {
    id: fila.alumno ?? "",
    nombre: nombreDe(fila),
    detalle: fila.codigo ?? (veces.get(nombreDe(fila).toLowerCase())! > 1 ? fila.correo : ""),
    demo: fila.demo,
  }]));
}
