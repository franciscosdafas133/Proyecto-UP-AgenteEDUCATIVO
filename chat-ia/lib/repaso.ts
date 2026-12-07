import { z } from "zod";
import { armarPanel, type FilaTema } from "@/lib/panel";
import type { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";
import { SIN_TEMA } from "@/lib/temas";

type Cliente = Awaited<ReturnType<typeof createClient>>;
type Lectura<T> = { data: T | null; error: { code: string } | null };

export const ESCALAS = {
  pruebas: "Porcentaje de aciertos en las pruebas del chat.",
  practicas: "Avance por casos de la práctica guiada.",
  quizzes: "Puntos sobre el máximo del intento.",
} as const;

export type ErrorRepaso = {
  turno_id: string;
  texto: string;
  tipo_error: string;
  detalle: string | null;
};

export type PracticaRepaso = {
  id: string;
  tema: string;
  terminado: boolean;
  avance: string;
};

export type QuizRepaso = {
  id: string;
  titulo: string;
  terminado: boolean;
  puntaje: string;
};

export type PruebasRepaso = { total: number; temas: FilaTema[] };

export type DatosRepaso = {
  turnos: FilaTema[] | null;
  pruebas: PruebasRepaso | null;
  errores: ErrorRepaso[] | null;
  practicas: PracticaRepaso[] | null;
  quizzes: QuizRepaso[] | null;
};

async function cargar<T, U>(
  fuente: string,
  leer: () => PromiseLike<Lectura<T>>,
  preparar: (filas: T) => U,
): Promise<U | null> {
  try {
    const { data, error } = await leer();
    if (error || data === null) {
      console.error("repaso", fuente, error?.code ?? "sin datos");
      return null;
    }
    return preparar(data);
  } catch {
    console.error("repaso", fuente, "lectura o cálculo fallido");
    return null;
  }
}

export async function cargarRepaso(supabase: Cliente, usuarioId: string) {
  const [turnos, pruebas, errores, practicas, quizzes] = await Promise.all([
    cargar("turnos", () => supabase
      .from("turnos")
      .select("sesion_id, rol, texto_anonimizado, paginas_recuperadas, creado")
      .order("creado", { ascending: true })
      .limit(2000), (filas) => armarPanel(filas.map((fila) => ({
      sesion_id: fila.sesion_id,
      alumno: "yo",
      de_demo: false,
      rol: fila.rol,
      texto: fila.texto_anonimizado,
      paginas: fila.paginas_recuperadas,
      creado: fila.creado,
    })), [], { incluirDemo: true }).temas.filter((fila) => fila.tema.id !== SIN_TEMA.id)),
    cargar("pruebas", () => supabase.rpc("mis_pruebas"), (filas) => ({
      total: filas.length,
      temas: armarPanel([], filas.map((fila) => ({
        ...fila,
        alumno: "yo",
        de_demo: false,
      })), { incluirDemo: true }).temas.filter((fila) => fila.tema.id !== SIN_TEMA.id),
    })),
    cargar("errores", () => supabase.rpc("mis_errores"), (filas) => filas),
    cargar("prácticas", () => supabase.from("practicas").select("id, tema, terminado, estado")
      .eq("user_id", usuarioId).order("actualizado", { ascending: false }).limit(15),
    (filas) => filas.map(filaPractica)),
    cargar("quizzes", async () => {
      // Igual que /api/quiz: la tabla solo la lee el servicio, y aquí se filtra al alumno de la sesión.
      const servicio = crearServicio();
      if (!servicio) throw new Error("Falta el servicio de quiz");
      const { data, error } = await servicio.from("quiz_intentos").select("id, titulo, terminado, estado")
        .eq("user_id", usuarioId).order("actualizado", { ascending: false }).limit(15);
      return { data, error };
    }, (filas) => filas.map(filaQuiz)),
  ]);
  return { turnos, pruebas, errores, practicas, quizzes };
}

const casoPractica = z.object({ caso: z.number().int().nonnegative() }).partial();

export function etiquetaPractica(terminado: boolean, estado: unknown) {
  if (terminado) return "Terminada";
  const caso = casoPractica.safeParse(estado);
  if (!caso.success || caso.data.caso === undefined) return "En curso";
  return `En curso · caso ${caso.data.caso + 1}`;
}

export function filaPractica(fila: { id: string; tema: string; terminado: boolean; estado: unknown }): PracticaRepaso {
  return {
    id: fila.id,
    tema: fila.tema,
    terminado: fila.terminado,
    avance: etiquetaPractica(fila.terminado, fila.estado),
  };
}

function resultadosDeEstado(estado: unknown) {
  if (!estado || typeof estado !== "object" || Array.isArray(estado)) return null;
  return (estado as { resultados?: unknown }).resultados ?? null;
}

export function filaQuiz(fila: { id: string; titulo: string; terminado: boolean; estado: unknown }): QuizRepaso {
  return {
    id: fila.id,
    titulo: fila.titulo,
    terminado: fila.terminado,
    puntaje: fila.terminado ? puntajeQuiz(resultadosDeEstado(fila.estado)) : "Sin calificar",
  };
}

export function armarVistaRepaso(datos: DatosRepaso) {
  const temas = datos.turnos ?? [];
  const conPractica = (datos.pruebas?.temas ?? [])
    .filter((fila) => fila.respuestas > 0)
    .sort((a, b) => (a.tasa ?? 1) - (b.tasa ?? 1));
  const porReforzar = conPractica.filter((fila) => fila.tasa !== null && fila.respuestas >= 2 && fila.tasa < 0.7);
  const sinPracticar = datos.pruebas
    ? temas.filter((fila) => fila.preguntas >= 2
      && !conPractica.some((prueba) => prueba.tema.id === fila.tema.id)).slice(0, 3)
    : [];
  const preguntasFalladas = conPractica.flatMap((fila) => fila.fallos.map((fallo) => ({ ...fallo, tema: fila.tema })));
  const listasVacias = [datos.turnos, datos.errores, datos.practicas, datos.quizzes]
    .every((lista) => lista?.length === 0);
  return {
    vacio: listasVacias && datos.pruebas?.total === 0,
    fallos: {
      turnos: datos.turnos === null,
      pruebas: datos.pruebas === null,
      practicas: datos.practicas === null,
      quizzes: datos.quizzes === null,
      errores: datos.errores === null,
    },
    temas,
    conPractica,
    porReforzar,
    sinPracticar,
    preguntasFalladas,
    confirmados: datos.errores ?? [],
    practicas: datos.practicas ?? [],
    quizzes: datos.quizzes ?? [],
  };
}

const resultadosQuiz = z.array(z.object({ puntos: z.number(), maximo: z.number().positive() })).min(1);
const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 });

export function puntajeQuiz(resultados: unknown) {
  const filas = resultadosQuiz.safeParse(resultados);
  if (!filas.success) return "Puntaje no disponible";
  const puntos = filas.data.reduce((total, fila) => total + fila.puntos, 0);
  const maximo = filas.data.reduce((total, fila) => total + fila.maximo, 0);
  return `${numero.format(puntos)} / ${numero.format(maximo)} puntos`;
}
