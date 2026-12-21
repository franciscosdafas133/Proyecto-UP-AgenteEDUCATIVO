"use server";

import { revalidatePath } from "next/cache";
import { casosDeBanco, elegirAlumnos, generarDatos, type AlumnoPrueba, type BancoPrueba } from "@/lib/datos-prueba";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";

const LOTE = 500;

type Servicio = NonNullable<ReturnType<typeof crearServicio>>;
type Resultado = { ok: boolean; mensaje?: string };

async function docenteActual(): Promise<string | null> {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return null;
  const { data: perfil } = await supabase.from("perfiles").select("rol").eq("user_id", user.id).maybeSingle();
  return perfil?.rol === "docente" ? user.id : null;
}

async function insertar(servicio: Servicio, tabla: string, filas: Record<string, unknown>[]) {
  for (let i = 0; i < filas.length; i += LOTE) {
    const { error } = await servicio.from(tabla as "datos_prueba").insert(filas.slice(i, i + LOTE) as never);
    // El mensaje de Postgres nombra la restricción; los valores van en details y no se registran.
    if (error) throw new Error(`${tabla}: ${error.code ?? ""} ${error.message}`);
  }
}

// Solo los datos de prueba de este docente (T53): el interruptor de uno no borra los de otro.
async function vaciar(servicio: Servicio, docenteId: string) {
  const { error } = await servicio.rpc("vaciar_datos_prueba", { p_docente: docenteId });
  if (error) throw new Error(`vaciar: ${error.code ?? error.message}`);
}

async function llenar(servicio: Servicio, docenteId: string) {
  const { data: secciones, error: e1 } = await servicio.from("secciones").select("id, nombre, curso_id").eq("docente_id", docenteId);
  if (e1) throw new Error(`secciones: ${e1.code}`);
  if (!secciones?.length) throw new Error("sin secciones");
  const nombreSeccion = new Map(secciones.map((s) => [s.id, s.nombre]));
  const { data: matriculas, error: e2 } = await servicio.from("matriculas").select("seccion_id, correo, user_id")
    .in("seccion_id", secciones.map((s) => s.id)).not("user_id", "is", null);
  if (e2) throw new Error(`matriculas: ${e2.code}`);
  // Solo cuentas demo: nunca se escriben datos falsos en la cuenta de un alumno real.
  const ids = [...new Set((matriculas ?? []).map((m) => m.user_id!))];
  const { data: demos, error: e3 } = await servicio.from("perfiles").select("user_id").in("user_id", ids).eq("es_demo", true).eq("rol", "alumno");
  if (e3) throw new Error(`perfiles: ${e3.code}`);
  const esDemo = new Set((demos ?? []).map((p) => p.user_id));
  const candidatos: AlumnoPrueba[] = (matriculas ?? [])
    .filter((m) => m.user_id && esDemo.has(m.user_id))
    .map((m) => ({ userId: m.user_id!, correo: m.correo, seccion: nombreSeccion.get(m.seccion_id) ?? m.seccion_id }));
  const alumnos = elegirAlumnos(candidatos);
  if (alumnos.length === 0) throw new Error("sin alumnos demo");

  const cursoId = secciones[0].curso_id;
  const { data: filasBanco, error: e4 } = await servicio.from("practica_bancos").select("id, tema, contenido").eq("curso_id", cursoId);
  if (e4) throw new Error(`bancos: ${e4.code}`);
  const bancos: BancoPrueba[] = (filasBanco ?? []).map((b) => ({ id: b.id, tema: b.tema, casos: casosDeBanco(b.contenido) }));
  const { data: alias, error: e5 } = await servicio.from("alias_alumno").select("correo, codigo");
  if (e5) throw new Error(`alias: ${e5.code}`);

  const lote = generarDatos({
    alumnos, bancos, cursoId, ahora: new Date(), semilla: Date.now() % 2147483647,
    conAlias: new Set((alias ?? []).map((a) => a.correo)),
    codigosUsados: new Set((alias ?? []).map((a) => a.codigo)),
  });
  if (lote.sesiones.length === 0) throw new Error("sin bancos con casos");

  // Primero el registro: si algo falla a medias, vaciar sabe qué borrar.
  await insertar(servicio, "datos_prueba", [
    ...lote.sesiones.map((f) => ({ tabla: "sesiones", id: f.id })),
    ...lote.practicas.map((f) => ({ tabla: "practicas", id: f.id })),
    ...lote.quizzes.map((f) => ({ tabla: "quiz_intentos", id: f.id })),
    ...lote.fotos.map((f) => ({ tabla: "foto_metricas", id: f.id })),
    ...lote.alias.map((f) => ({ tabla: "alias_alumno", id: f.correo })),
  ].map((fila) => ({ ...fila, docente_id: docenteId })));
  await insertar(servicio, "sesiones", lote.sesiones);
  // Las preguntas antes que las respuestas: la respuesta apunta a su pregunta.
  await insertar(servicio, "turnos", lote.turnos.filter((t) => t.rol === "user"));
  await insertar(servicio, "turnos", lote.turnos.filter((t) => t.rol !== "user"));
  await insertar(servicio, "etiquetas", lote.etiquetas);
  await insertar(servicio, "pruebas", lote.pruebas);
  await insertar(servicio, "practicas", lote.practicas);
  await insertar(servicio, "practica_eventos", lote.eventos);
  await insertar(servicio, "quiz_intentos", lote.quizzes);
  await insertar(servicio, "foto_metricas", lote.fotos);
  await insertar(servicio, "alias_alumno", lote.alias);
}

// Un cambio a la vez: dos encendidos cruzados se borrarían el registro entre sí y
// chocarían al crear los alias. La app corre en una sola instancia, así que basta en memoria.
let enCurso = false;

// Encendido: borra lo anterior y crea datos nuevos con fechas de hoy. Apagado: borra lo creado.
export async function cambiarDatosPrueba(encender: boolean): Promise<Resultado> {
  const docenteId = await docenteActual();
  if (!docenteId) return { ok: false, mensaje: "Solo un docente puede cambiar los datos de prueba." };
  const servicio = crearServicio();
  if (!servicio) return { ok: false, mensaje: "El servidor no tiene acceso a la base para los datos de prueba." };
  if (enCurso) return { ok: false, mensaje: "Ya se están cambiando los datos de prueba. Espera unos segundos y vuelve a intentarlo." };
  enCurso = true;
  try {
    return await cambiar(servicio, docenteId, encender);
  } finally {
    enCurso = false;
  }
}

async function cambiar(servicio: Servicio, docenteId: string, encender: boolean): Promise<Resultado> {
  try {
    await vaciar(servicio, docenteId);
    if (encender) await llenar(servicio, docenteId);
  } catch (error) {
    console.error("datos de prueba", error instanceof Error ? error.message : "error");
    if (encender) {
      try {
        await vaciar(servicio, docenteId);
      } catch {
        // El registro conserva lo creado: el próximo intento lo vuelve a borrar.
      }
    }
    revalidatePath("/docente");
    const motivo = error instanceof Error ? error.message : "";
    if (motivo === "sin secciones") return { ok: false, mensaje: "No tienes secciones asignadas: no hay a quién llenar con datos de prueba." };
    if (motivo === "sin alumnos demo") return { ok: false, mensaje: "Tus secciones no tienen cuentas demo para llenar con datos de prueba." };
    return { ok: false, mensaje: encender ? "No se pudieron crear los datos de prueba." : "No se pudieron borrar los datos de prueba." };
  }
  revalidatePath("/docente");
  return { ok: true };
}
