"use server";

import { revalidatePath } from "next/cache";
import { esEquipo } from "@/lib/desarrollador-datos";
import { guardarDecisiones, type Decidida } from "@/lib/diagnostico-datos";

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function valida(crudo: unknown): crudo is Decidida {
  const d = crudo as Partial<Decidida> | null;
  return typeof d?.item === "string" && d.item.length <= 60 && (d.acierto === null || typeof d.acierto === "boolean")
    && (d.visto === null || (typeof d.visto === "string" && !Number.isNaN(Date.parse(d.visto))));
}

/** Una persona del equipo decide si algo está bien; con `acierto` en null lo deshace. La base vuelve a comprobar el permiso. */
export async function decidir(intento: string, decisiones: Decidida[]): Promise<"ok" | "cambio" | "error"> {
  if (!(await esEquipo())) return "error";
  if (!UUID.test(intento) || !Array.isArray(decisiones) || decisiones.length === 0 || decisiones.length > 100 || !decisiones.every(valida)) return "error";
  const estado = await guardarDecisiones(intento, decisiones.map(({ item, acierto, visto }) => ({ item, acierto, visto })));
  if (estado !== "error") revalidatePath("/desarrollador/diagnostico");
  return estado;
}
