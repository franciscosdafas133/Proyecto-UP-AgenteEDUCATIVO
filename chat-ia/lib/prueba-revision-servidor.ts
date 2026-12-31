import "server-only";
import { contenidoPrueba, PARTES, VEREDICTOS, type ContenidoPrueba, type Marca, type Parte, type Revision } from "@/lib/prueba-revision";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

// Lo sube el equipo con ~/eduka-privado/prueba-entrada/subir_vista.py (fuera del repositorio).
export const OBJETO_VISTA = { bucket: "solucionarios", ruta: "prueba/vista-previa.json" };

/** El contenido de la prueba con sus claves, solo para la docente. null si no está subido o no tiene la forma esperada. */
export async function leerContenido(): Promise<ContenidoPrueba | null> {
  const servicio = crearServicio();
  if (!servicio) return null;
  const { data, error } = await servicio.storage.from(OBJETO_VISTA.bucket).download(OBJETO_VISTA.ruta);
  if (error || !data) {
    console.error("vista previa de la prueba", error?.message ?? "sin datos");
    return null;
  }
  try {
    const leido = contenidoPrueba.safeParse(JSON.parse(await data.text()));
    if (!leido.success) console.error("vista previa de la prueba: forma inesperada");
    return leido.success ? leido.data : null;
  } catch {
    return null;
  }
}

/** Lo que la docente ya marcó, con su sesión (la base solo le deja leer lo suyo). null si no se pudo leer. */
export async function leerRevision(): Promise<Revision | null> {
  const { data, error } = await (await createClient()).from("prueba_revision")
    .select("parte, item, contenido, diseno, comentario");
  if (error) {
    console.error("revisión de la prueba", error.code);
    return null;
  }
  const revision: Revision = {};
  for (const fila of data ?? []) {
    if (!PARTES.includes(fila.parte as Parte)) continue;
    const marca: Marca = {
      contenido: VEREDICTOS.find((v) => v === fila.contenido) ?? null,
      diseno: fila.diseno === "si" || fila.diseno === "cambiar" ? fila.diseno : null,
      comentario: fila.comentario ?? "",
    };
    revision[`${fila.parte}/${fila.item}`] = marca;
  }
  return revision;
}
