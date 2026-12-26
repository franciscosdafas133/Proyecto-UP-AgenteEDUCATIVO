import "server-only";
import { z } from "zod";
import { validarEncuesta, validarRespuestas, type Vista } from "@/lib/prueba-entrada";

const guardado = {
  id: z.uuid(), parte: z.enum(["prueba", "encuesta"]), version: z.number().int().positive(), editor: z.uuid(), paso: z.number().int().positive().max(1_000_000),
  posicion: z.number().int().min(0).max(100), respuestas: z.unknown(),
};
export const pedidoPrueba = z.discriminatedUnion("accion", [
  z.object({ accion: z.literal("entrar"), codigo: z.string().max(60) }),
  z.object({ accion: z.literal("guardar"), ...guardado }),
  z.object({ accion: z.literal("entregar"), ...guardado }),
]);

// Lista cerrada de lo que sale al navegador: zod descarta cualquier otro campo, así que una clave que llegara
// a la base por error tampoco saldría de aquí.
const opciones = z.array(z.object({ id: z.string(), texto: z.string(), sola: z.literal(true).optional() })).nullable();
const abierta = {
  momento: z.string(), id: z.uuid(), version: z.number(), editor: z.uuid().nullable(),
  paso: z.number(), pasos: z.record(z.string(), z.number()), posicion: z.number(), respuestas: z.unknown(),
};
const vista = z.discriminatedUnion("estado", [
  z.object({ estado: z.literal("cerrada"), guardada: z.boolean() }),
  z.object({ estado: z.literal("fuera_de_lista"), correo: z.string() }),
  z.object({ estado: z.literal("sin_prueba") }),
  z.object({ estado: z.enum(["codigo", "terminada"]), momento: z.string() }),
  z.object({
    estado: z.literal("en_curso"), ...abierta,
    forma: z.object({
      instrucciones: z.string(),
      preguntas: z.array(z.object({
        id: z.string(), tipo: z.enum(["opcion", "texto"]), consigna: z.string(), texto: z.string().nullable(), opciones,
      })),
      parrafo: z.object({ id: z.string(), consigna: z.string(), texto: z.string() }),
    }),
  }),
  z.object({
    estado: z.literal("encuesta"), ...abierta,
    encuesta: z.object({
      preguntas: z.array(z.object({
        id: z.string(), parte: z.string(), tipo: z.enum(["opcion", "varias", "numero", "escala"]), consigna: z.string(), opciones,
      })),
    }).transform((e) => e.preguntas),
  }),
]);

/** Lo que respondió la base, listo para el navegador; null si no tiene la forma esperada. */
export function leerVista(dato: unknown): Vista | null {
  const leida = vista.safeParse(dato);
  if (!leida.success) return null;
  const { data } = leida;
  // Si lo guardado no calzara con las preguntas, mostrarlo vacío haría que el próximo guardado lo borre: mejor fallar.
  if (data.estado === "en_curso") {
    const respuestas = validarRespuestas(data.forma, data.respuestas);
    return respuestas && { ...data, respuestas };
  }
  if (data.estado === "encuesta") {
    const respuestas = validarEncuesta(data.encuesta, data.respuestas);
    return respuestas && { ...data, respuestas };
  }
  return data;
}

export const resultadoCodigo = z.discriminatedUnion("estado", [
  z.object({ estado: z.literal("codigo_incorrecto") }),
  z.object({ estado: z.literal("espera"), segundos: z.number() }),
]);

export const resultadoGuardar = z.discriminatedUnion("estado", [
  z.object({ estado: z.literal("guardado"), version: z.number() }),
  z.object({ estado: z.enum(["atrasado", "conflicto"]), version: z.number(), editor: z.uuid().nullable(), paso: z.number() }),
  z.object({ estado: z.literal("entregada") }),
  z.object({ estado: z.literal("sin_prueba") }),
]);
