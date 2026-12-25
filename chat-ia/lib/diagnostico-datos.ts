import "server-only";
import type { SupabaseClient } from "@supabase/supabase-js";
import { cookies } from "next/headers";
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

/** El nombre y el correo se quitan aquí cuando están ocultos: no llegan a la página. */
function presentar({ numero, nombre, correo, ...persona }: PersonaBase, ocultos: boolean): Persona {
  if (!ocultos) return { ...persona, etiqueta: nombre ?? correo, correo };
  return { ...persona, etiqueta: numero === null ? "Inscrito sin cuenta" : `Alumno ${String(numero).padStart(2, "0")}`, correo: null };
}

/** `datos` es null si no hay una prueba cargada de ese momento. */
export async function leerDiagnostico(momento: Momento): Promise<{ error: boolean; datos: Diagnostico | null }> {
  const { data, error } = await (await cliente()).rpc("diagnostico_leer", { p_momento: momento });
  if (error) {
    console.error("diagnóstico lectura", error.code);
    return { error: true, datos: null };
  }
  if (!data) return { error: false, datos: null };
  const ocultos = (await cookies()).get("eduka_ocultar_nombres")?.value === "1";
  const personas = data.personas.map((persona) => presentar(persona, ocultos));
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
