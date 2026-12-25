import { cache } from "react";
import {
  DIAS_ACTIVOS,
  DIAS_FOTO,
  DIAS_PANEL,
  normalizarQuiz,
  type FilaQuizCruda,
  type FilaQuizVista,
} from "./metricas-panel";
import type { Ficha } from "./ficha-alumno";
import type { Consulta, FilaPrueba, FilaTurno, Panel } from "./panel";
import type { FilaEvento } from "./practica-panel";
import { createClient } from "./supabase/server";
import { crearServicio } from "./supabase/servicio";

const PAGINA = 1000;
const MAX_PAGINAS = 20;

export type Lectura<T> = { error: boolean; filas: T[]; completo: boolean; falloParcial: boolean };

type ErrorLectura = { code?: string } | null;
type Pedido = PromiseLike<{ data: unknown; error: ErrorLectura }>;

// Sin sección, las RPC usan su firma original: todas las secciones propias del docente.
export function alcance(seccion?: string) {
  return seccion ? { p_seccion: seccion } : {};
}

async function filasDe(consulta: Pedido): Promise<{ filas: unknown[]; error: ErrorLectura }> {
  const { data, error } = await consulta;
  return { filas: Array.isArray(data) ? data : [], error };
}

export async function paginar<T>(pedirRango: (desde: number, hasta: number) => Pedido, pedirTodo: () => Pedido): Promise<Lectura<T>> {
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

export const docenteActual = cache(async () => {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  return user?.id ?? null;
});

// Estas tres lecturas traen texto de los alumnos: la base solo se las da al servidor, a nombre de la docente de la
// sesión. Sirven para calcular; al navegador va el resultado de panelSinTexto() o fichaSinTexto().
// En todas las lecturas, `docente` es para el equipo: sale de leerSeccionesEquipo(), tras comprobar esEquipo().
async function leerSala<T>(que: "turnos" | "pruebas" | "practicas", seccion: string | undefined, dias: number, deQuien?: string): Promise<Lectura<T>> {
  const docente = deQuien ?? await docenteActual();
  const servicio = crearServicio();
  if (!docente || !servicio) {
    console.error("docente lectura", docente ? "falta la clave del servidor" : "sin sesión");
    return { error: true, filas: [], completo: false, falloParcial: false };
  }
  const pedir = () => servicio.rpc("sala_docente", { p_docente: docente, p_que: que, ...alcance(seccion), p_dias: dias });
  return paginar<T>((desde, hasta) => pedir().range(desde, hasta), pedir);
}

export const leerTurnos = cache((seccion?: string, dias: number = DIAS_PANEL, docente?: string) =>
  leerSala<FilaTurno>("turnos", seccion, dias, docente));
export const leerPruebasDocente = cache((seccion?: string, dias: number = DIAS_PANEL, docente?: string) =>
  leerSala<FilaPrueba>("pruebas", seccion, dias, docente));
export const leerPracticas = cache((seccion?: string, dias: number = DIAS_PANEL, docente?: string) =>
  leerSala<FilaEvento>("practicas", seccion, dias, docente));

/** Lo que la docente lee con su cuenta, pedido por el servidor a su nombre. Incluye las cuentas de demostración. */
async function leerPorDocente<T>(docente: string, que: "quiz" | "fotos" | "foto_errores" | "activos_quiz" | "intentos", seccion: string | undefined, dias: number) {
  const servicio = crearServicio();
  if (!servicio) return { data: null, error: { code: "falta la clave del servidor" } };
  const { data, error } = await servicio.rpc("sala_docente", { p_docente: docente, p_que: que, ...alcance(seccion), p_dias: dias });
  return { data: data as T[] | null, error };
}

/** Todas las secciones con su docente, para el equipo. Si un nombre se repite, dice de qué curso y docente es, y si aún se repite, cuándo termina. */
export async function leerSeccionesEquipo(): Promise<{ error: boolean; filas: { id: string; nombre: string; docente: string }[] }> {
  const { data, error } = await crearServicio()?.from("secciones").select("id, nombre, docente_id, cursos(nombre, fin_semestre)").order("nombre").order("id")
    ?? { data: null, error: { code: "falta la clave del servidor" } };
  if (error) console.error("equipo secciones", error.code);
  const filas = data ?? [];
  const docentes = [...new Set(filas.map((fila) => fila.docente_id))].sort();
  const secciones = filas.map(({ id, nombre, docente_id: docente, cursos }) => ({
    id,
    docente,
    fin: cursos?.fin_semestre,
    nombre: filas.filter((otra) => otra.nombre === nombre).length > 1
      ? `${nombre} · ${cursos?.nombre} · docente ${docentes.indexOf(docente) + 1}` : nombre,
  }));
  return {
    error: Boolean(error),
    filas: secciones.map(({ id, docente, fin, nombre }) => ({
      id,
      docente,
      nombre: secciones.filter((otra) => otra.nombre === nombre).length > 1
        ? `${nombre} · termina el ${fin?.split("-").reverse().join("/")}` : nombre,
    })),
  };
}

const sinTexto = (consulta: Consulta): Consulta => ({ ...consulta, texto: "", detalle: "", vector: undefined });

/** El panel con los mismos números y sin nada que haya escrito un alumno (el detalle de un error cita sus palabras). */
export function panelSinTexto(panel: Panel): Panel {
  const { temas, frecuentes, vacios, valoraciones, erroresIA } = panel;
  return {
    ...panel,
    temas: temas.map((fila) => ({ ...fila, pedidos: [] })),
    frecuentes: frecuentes.map((grupo) => ({ ...grupo, texto: "" })),
    vacios: vacios.map(sinTexto),
    valoraciones: { ...valoraciones, malas: valoraciones.malas.map(sinTexto) },
    erroresIA: {
      ...erroresIA,
      grupos: erroresIA.grupos.map((grupo) => ({ ...grupo, casos: grupo.casos.map(sinTexto) })),
      pendientes: erroresIA.pendientes.map(sinTexto),
      descartes: erroresIA.descartes.map(sinTexto),
    },
  };
}

export function fichaSinTexto(ficha: Ficha): Ficha {
  return {
    ...ficha,
    preguntas: ficha.preguntas.map(sinTexto),
    errores: ficha.errores.map(sinTexto),
    descartados: ficha.descartados.map(sinTexto),
  };
}

export const leerQuiz = cache(async (conDemo: boolean, seccion?: string, dias: number = DIAS_PANEL, docente?: string): Promise<{
  error: boolean;
  filas: FilaQuizVista[];
  detalle: boolean;
  demoAplicado: boolean;
}> => {
  if (docente) {
    const { data, error } = await leerPorDocente<FilaQuizCruda>(docente, "quiz", seccion, dias);
    if (error) console.error("docente quiz", error.code);
    return { error: Boolean(error), filas: normalizarQuiz(data ?? [], true), detalle: true, demoAplicado: true };
  }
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

export const leerFotos = cache(async (conDemo: boolean, seccion?: string, docente?: string) => {
  if (docente) {
    const [fotos, errores] = await Promise.all([
      leerPorDocente<{ estado: string; total: number }>(docente, "fotos", seccion, DIAS_FOTO),
      leerPorDocente<{ tema: string; tipo: string; total: number }>(docente, "foto_errores", seccion, DIAS_FOTO),
    ]);
    if (fotos.error) console.error("docente fotos", fotos.error.code);
    return {
      error: Boolean(fotos.error),
      filas: fotos.data ?? [],
      errores: errores.data ?? [],
      errorDetalle: Boolean(errores.error),
      demoAplicado: true,
    };
  }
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

export const leerActivosQuiz = cache(async (conDemo: boolean, seccion?: string, docente?: string) => {
  const { data, error } = docente
    ? await leerPorDocente<{ alumno: string }>(docente, "activos_quiz", seccion, DIAS_ACTIVOS)
    : await (await createClient()).rpc("activos_quiz_docente", { ...alcance(seccion), p_dias: DIAS_ACTIVOS, p_incluir_demo: conDemo });
  if (error) return { ok: false, alumnos: [] as string[] };
  return { ok: true, alumnos: (data ?? []).map((fila) => fila.alumno).filter((alumno) => Boolean(alumno)) };
});

/** Conteo global de una semana: no depende de la sección. Cuenta a alumnos reales, así que a una docente de demostración no se le pide. */
export async function leerIntentos(docente?: string) {
  const quien = docente ?? await docenteActual();
  const cliente = docente ? crearServicio() : await createClient();
  if (!quien || !cliente) return { data: null, error: null };
  const { data: perfil, error } = await cliente.from("perfiles").select("es_demo").eq("user_id", quien).maybeSingle();
  if (error || !perfil || perfil.es_demo) return { data: null, error };
  return docente
    ? leerPorDocente<{ dia: string; tipo: string; total: number }>(docente, "intentos", undefined, 7)
    : (await createClient()).rpc("intentos_seguridad_docente", { p_dias: 7 });
}
