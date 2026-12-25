import "server-only";
import type { SupabaseClient } from "@supabase/supabase-js";
import { nombreAlumno, quienEs, type FilaAlumno } from "./desarrollador";
import { leerAlumnos, nombresOcultos } from "./desarrollador-datos";
import type { Diagnostico, Persona } from "./diagnostico";
import { createClient } from "./supabase/server";

// Todo se lee con la cuenta de quien mira, sin la clave del servidor: la base comprueba el permiso en cada llamada.

export const MOMENTOS = { entrada: "Prueba de entrada", salida: "Prueba de salida" } as const;
export type Momento = keyof typeof MOMENTOS;
export type Decidida = { item: string; acierto: boolean | null; visto: string | null };

type PersonaBase = Omit<Persona, "etiqueta" | "correo"> & { numero: number | null; nombre: string | null; correo: string };
type Funciones = {
  diagnostico_leer: { Args: { p_momento: Momento }; Returns: (Omit<Diagnostico, "personas"> & { personas: PersonaBase[] }) | null };
  diagnostico_decidir: { Args: { p_intento: string; p_decisiones: Decidida[] }; Returns: undefined };
};
type Base = { public: { Tables: Record<never, never>; Views: Record<never, never>; Functions: Funciones } };

const cliente = async () => (await createClient()) as unknown as SupabaseClient<Base>;

/** El nombre y el código son los del resto de /desarrollador; si no se pudieron leer, el nombre de Google. Ocultos se quitan aquí: no llegan a la página. */
function presentar({ numero, nombre, correo, ...persona }: PersonaBase, ocultos: boolean, alumnos: FilaAlumno[] | null): Persona {
  if (ocultos) return { ...persona, etiqueta: numero === null ? "Inscrito sin cuenta" : nombreAlumno({ alumno: numero }), correo: null };
  const suyo = alumnos?.find((fila) => numero === null ? fila.correo === correo : fila.alumno === numero);
  return { ...persona, etiqueta: quienEs(suyo ?? { nombre, codigo: null, correo })!, correo };
}

/** `datos` es null si no hay una prueba cargada de ese momento. */
export async function leerDiagnostico(momento: Momento): Promise<{ error: boolean; datos: Diagnostico | null }> {
  const [{ data, error }, ocultos, alumnos] = await Promise.all([
    cliente().then((base) => base.rpc("diagnostico_leer", { p_momento: momento })), nombresOcultos(), leerAlumnos(),
  ]);
  if (error) {
    console.error("diagnóstico lectura", error.code);
    return { error: true, datos: null };
  }
  if (!data) return { error: false, datos: null };
  const personas = data.personas.map((persona) => presentar(persona, ocultos, alumnos));
  // Ocultos quedan en el orden de su número, que es como llegan: el orden alfabético daría pistas.
  if (!ocultos) personas.sort((a, b) => a.etiqueta.localeCompare(b.etiqueta, "es"));
  return { error: false, datos: { ...data, personas } };
}

/** «cambio»: otra persona decidió lo mismo mientras tanto, y no se guardó nada. */
export async function guardarDecisiones(intento: string, decisiones: Decidida[]): Promise<"ok" | "cambio" | "error"> {
  const { error } = await (await cliente()).rpc("diagnostico_decidir", { p_intento: intento, p_decisiones: decisiones });
  if (!error) return "ok";
  console.error("diagnóstico decidir", error.code);
  return error.code === "PT409" ? "cambio" : "error";
}
