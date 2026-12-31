// Revisión de la prueba de entrada por la docente (/docente/prueba): lo que comparten la página y sus acciones.
// Las preguntas, sus claves y la encuesta no van al repositorio (es público): se leen de Storage, en privado.
import { z } from "zod";

export const PARTES = ["A", "B", "encuesta", "consultas", "general"] as const;
export type Parte = (typeof PARTES)[number];
export const VEREDICTOS = ["si", "cambiar", "quitar"] as const;
export type Veredicto = (typeof VEREDICTOS)[number];
export const MAX_COMENTARIO = 2000;
export const ITEM = /^[a-z0-9_-]{1,40}$/;

const opciones = z.array(z.object({ id: z.string(), texto: z.string(), sola: z.literal(true).optional() })).nullable();
const forma = z.object({
  forma: z.string(),
  instrucciones: z.string(),
  preguntas: z.array(z.object({
    id: z.string(), unidad: z.number(), contenido: z.string(), tipo: z.enum(["opcion", "texto"]),
    consigna: z.string(), texto: z.string().nullable(), opciones, puntos: z.number(),
    clave: z.array(z.string()), porque: z.string(),
  })),
  parrafo: z.object({
    id: z.string(), consigna: z.string(), texto: z.string(), puntos: z.number(),
    errores: z.array(z.object({ id: z.string(), contenido: z.string(), fragmento: z.string(), correccion: z.array(z.string()) })),
  }),
});
export const contenidoPrueba = z.object({
  version: z.string(),
  formas: z.object({ A: forma, B: forma }),
  encuesta: z.object({
    preguntas: z.array(z.object({
      id: z.string(), parte: z.string(), tipo: z.enum(["opcion", "varias", "numero", "escala"]), consigna: z.string(), opciones,
    })),
  }),
  consultas: z.array(z.object({ id: z.string().regex(ITEM), pregunta: z.string(), propuesta: z.string() })),
});
export type ContenidoPrueba = z.infer<typeof contenidoPrueba>;
export type FormaRevision = z.infer<typeof forma>;

export type Marca = { contenido: Veredicto | null; diseno: "si" | "cambiar" | null; comentario: string };
export type Revision = Record<string, Marca>;
export const MARCA_VACIA: Marca = { contenido: null, diseno: null, comentario: "" };
export const claveDe = (parte: Parte, item: string) => `${parte}/${item}`;

/** Una pantalla está revisada si tiene veredicto de contenido (las consultas, si tienen respuesta escrita). */
export function revisada(parte: Parte, marca: Marca | undefined) {
  if (!marca) return false;
  return parte === "consultas" ? marca.comentario.trim() !== "" : marca.contenido !== null;
}
