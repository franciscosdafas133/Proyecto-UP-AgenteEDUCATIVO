import { cache } from "react";
import {
  DIAS_ACTIVOS,
  DIAS_FOTO,
  DIAS_PANEL,
  normalizarQuiz,
  type FilaQuizCruda,
  type FilaQuizVista,
} from "./metricas-panel";
import type { FilaPrueba, FilaTurno } from "./panel";
import type { FilaEvento } from "./practica-panel";
import { createClient } from "./supabase/server";

const PAGINA = 1000;
const MAX_PAGINAS = 20;

export type Lectura<T> = { error: boolean; filas: T[]; completo: boolean; falloParcial: boolean };

type ErrorLectura = { code?: string } | null;
type Consulta = PromiseLike<{ data: unknown; error: ErrorLectura }>;

// Sin sección, las RPC usan su firma original: todas las secciones propias del docente.
export function alcance(seccion?: string) {
  return seccion ? { p_seccion: seccion } : {};
}

async function filasDe(consulta: Consulta): Promise<{ filas: unknown[]; error: ErrorLectura }> {
  const { data, error } = await consulta;
  return { filas: Array.isArray(data) ? data : [], error };
}

async function paginar<T>(pedirRango: (desde: number, hasta: number) => Consulta, pedirTodo: () => Consulta): Promise<Lectura<T>> {
  const filas: T[] = [];
  let firmaInicial = "";
  for (let i = 0; i < MAX_PAGINAS; i += 1) {
    const desde = i * PAGINA;
    const lote = await filasDe(pedirRango(desde, desde + PAGINA - 1));
    if (lote.error) {
      // Ya hay filas: se conservan y no se anuncia como tope de volumen.
      if (filas.length > 0) return { error: false, filas, completo: false, falloParcial: true };
      const todo = await filasDe(pedirTodo());
      if (todo.error) {
        console.error("docente lectura", todo.error.code);
        return { error: true, filas: [], completo: false, falloParcial: false };
      }
      const sueltos = todo.filas as T[];
      return { error: false, filas: sueltos, completo: sueltos.length < PAGINA, falloParcial: false };
    }
    const pagina = lote.filas as T[];
    const firma = pagina.length > 0 ? JSON.stringify(pagina[0]) : "";
    if (i === 0) firmaInicial = firma;
    else if (firma && firma === firmaInicial) {
      // El rango no avanzó: nos quedamos con la primera página y lo anunciamos.
      return { error: false, filas, completo: filas.length < PAGINA, falloParcial: false };
    }
    filas.push(...pagina);
    if (pagina.length < PAGINA) return { error: false, filas, completo: true, falloParcial: false };
  }
  return { error: false, filas, completo: false, falloParcial: false };
}

export const leerTurnos = cache(async (seccion?: string, dias: number = DIAS_PANEL): Promise<Lectura<FilaTurno>> => {
  const supabase = await createClient();
  return paginar(
    (desde, hasta) => supabase.rpc("turnos_docente", { ...alcance(seccion), p_dias: dias }).range(desde, hasta),
    () => supabase.rpc("turnos_docente", { ...alcance(seccion), p_dias: dias }),
  );
});

export const leerPruebasDocente = cache(async (seccion?: string, dias: number = DIAS_PANEL): Promise<Lectura<FilaPrueba>> => {
  const supabase = await createClient();
  const conVentana = await paginar<FilaPrueba>(
    (desde, hasta) => supabase.rpc("pruebas_docente", { ...alcance(seccion), p_dias: dias }).range(desde, hasta),
    () => supabase.rpc("pruebas_docente", { ...alcance(seccion), p_dias: dias }),
  );
  if (!conVentana.error) return conVentana;
  return paginar(
    (desde, hasta) => supabase.rpc("pruebas_docente", alcance(seccion)).range(desde, hasta),
    () => supabase.rpc("pruebas_docente", alcance(seccion)),
  );
});

export const leerPracticas = cache(async (seccion?: string, dias: number = DIAS_PANEL): Promise<Lectura<FilaEvento>> => {
  const supabase = await createClient();
  return paginar(
    (desde, hasta) => supabase.rpc("practicas_docente", { ...alcance(seccion), p_dias: dias }).range(desde, hasta),
    () => supabase.rpc("practicas_docente", { ...alcance(seccion), p_dias: dias }),
  );
});

export const leerQuiz = cache(async (conDemo: boolean, seccion?: string, dias: number = DIAS_PANEL): Promise<{
  error: boolean;
  filas: FilaQuizVista[];
  detalle: boolean;
  demoAplicado: boolean;
}> => {
  const supabase = await createClient();
  const detallado = await supabase.rpc("quiz_practico_docente", { ...alcance(seccion), p_dias: dias, p_incluir_demo: conDemo });
  if (!detallado.error) {
    return {
      error: false,
      filas: normalizarQuiz((detallado.data ?? []) as FilaQuizCruda[], true),
      detalle: true,
      demoAplicado: true,
    };
  }
  const viejo = await supabase.rpc("quiz_practico_docente", { ...alcance(seccion), p_dias: dias });
  if (viejo.error) {
    console.error("docente quiz", viejo.error.code);
    return { error: true, filas: [], detalle: false, demoAplicado: false };
  }
  return {
    error: false,
    filas: normalizarQuiz((viejo.data ?? []) as FilaQuizCruda[], false),
    detalle: false,
    demoAplicado: false,
  };
});

export const leerFotos = cache(async (conDemo: boolean, seccion?: string) => {
  const supabase = await createClient();
  const detallada = await supabase.rpc("fotos_docente", { ...alcance(seccion), p_dias: DIAS_FOTO, p_incluir_demo: conDemo });
  if (!detallada.error) {
    const errores = await supabase.rpc("foto_errores_docente", { ...alcance(seccion), p_dias: DIAS_FOTO, p_incluir_demo: conDemo });
    return {
      error: false,
      filas: detallada.data ?? [],
      errores: errores.data ?? [],
      errorDetalle: Boolean(errores.error),
      demoAplicado: true,
    };
  }
  const vieja = await supabase.rpc("fotos_docente", alcance(seccion));
  if (vieja.error) {
    console.error("docente fotos", vieja.error.code);
    return { error: true, filas: [], errores: [], errorDetalle: true, demoAplicado: false };
  }
  const errores = await supabase.rpc("foto_errores_docente", { ...alcance(seccion), p_dias: DIAS_FOTO });
  return {
    error: false,
    filas: vieja.data ?? [],
    errores: errores.data ?? [],
    errorDetalle: Boolean(errores.error),
    demoAplicado: false,
  };
});

export const leerActivosQuiz = cache(async (conDemo: boolean, seccion?: string) => {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("activos_quiz_docente", { ...alcance(seccion), p_dias: DIAS_ACTIVOS, p_incluir_demo: conDemo });
  if (error) return { ok: false, alumnos: [] as string[] };
  return { ok: true, alumnos: (data ?? []).map((fila) => fila.alumno).filter((alumno) => Boolean(alumno)) };
});

export async function leerHilo(sesionId: string, seccion?: string) {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("hilo_docente", { ...alcance(seccion), p_sesion: sesionId });
  if (error) {
    console.error("docente hilo", error.code);
    return { error: true, turnos: [] as { rol: string; texto: string | null; creado: string }[] };
  }
  return { error: false, turnos: data ?? [] };
}
