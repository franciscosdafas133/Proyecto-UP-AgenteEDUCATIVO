import { cache } from "react";
import { createClient } from "./supabase/server";

export type IdentidadAlumno = { nombre: string; apellido: string; codigo: string };
export type Alias = IdentidadAlumno & { correo: string };
export type Directorio = Record<string, IdentidadAlumno>;

export function esCodigoAlumno(valor: string | undefined): valor is string {
  return !!valor && /^000\d{6}$/.test(valor);
}

export function presentar(directorio: Directorio, correo: string): { nombre: string; codigo: string } {
  const alias = directorio[correo.trim().toLowerCase()];
  if (!alias) return { nombre: "Alumno", codigo: "" };
  return { nombre: `${alias.nombre} ${alias.apellido}`.replace(/\s+/g, " ").trim(), codigo: alias.codigo };
}

export function mostrar(directorio: Directorio, alumno: string): { nombre: string; codigo: string } {
  if (!alumno.includes("@")) return { nombre: alumno, codigo: "" };
  return presentar(directorio, alumno);
}

export function correoDeCodigo(alias: Iterable<Alias>, codigo: string | undefined): string | undefined {
  if (!esCodigoAlumno(codigo)) return undefined;
  for (const fila of alias) if (fila.codigo === codigo) return fila.correo;
  return undefined;
}

export const cargarAlias = cache(async (correos: string[], seccion?: string): Promise<Alias[]> => {
  const unicos = [...new Set(correos.map((correo) => correo.trim().toLowerCase()).filter((correo) => correo.includes("@")))];
  if (unicos.length === 0) return [];
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("alias_de_alumnos", {
    p_correos: unicos,
    ...(seccion ? { p_seccion: seccion } : {}),
  });
  if (error || !Array.isArray(data)) {
    console.error("alias alumnos", error?.code);
    return [];
  }
  return data.filter((fila): fila is Alias =>
    typeof fila.correo === "string"
    && typeof fila.nombre === "string"
    && typeof fila.apellido === "string"
    && esCodigoAlumno(fila.codigo),
  );
});

export function directorioDe(alias: Alias[]): Directorio {
  const directorio: Directorio = {};
  for (const fila of alias) directorio[fila.correo] = { nombre: fila.nombre, apellido: fila.apellido, codigo: fila.codigo };
  return directorio;
}
