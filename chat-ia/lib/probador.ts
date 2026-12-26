// Apartado de pruebas (/pruebas): lo que comparten la página, la franja y las rutas.

export type Simulado = {
  numero: number;
  nombre: string;
  ultima: string | null;
  conversaciones: number;
  practicas: number;
  quizzes: number;
  prueba: "entregada" | "empezada" | "sin empezar";
};
export type TurnoSimulado = { sesion_id: string; turno_id: string; rol: string; texto: string | null; creado: string };

/** La sesión de Google de quien prueba, mientras usa otra cuenta. No es un permiso: la base lo comprueba con ella cada vez. */
export const GALLETA_PROPIA = "eduka-propia";
/** Solo es el texto de la franja. */
export const GALLETA_FRANJA = "eduka-prueba";
/** Esta persona puede probar: solo pinta el botón «Modo de pruebas». El permiso lo comprueba la base en /pruebas y en cada acción. */
export const GALLETA_BOTON = "eduka-puede-probar";
/** Fecha del curso elegida en /pruebas (AAAA-MM-DD). Solo vale si la cuenta es de demostración según la base. */
export const GALLETA_FECHA = "eduka-fecha-prueba";
/** Número y texto de la franja para la docente de la sección. */
export const SALA = "0";

/** La página de siempre de cada persona, en su propia cuenta. */
export const lugarDe = (acceso: string | null | undefined, rol: string | null | undefined) =>
  acceso === "desarrollador" ? "/desarrollador" : rol === "docente" ? "/docente" : "/";

/**
 * Qué pinta el layout, sin consultar la base. null: una cuenta normal. «boton»: la cuenta propia de quien puede probar.
 * «terminar»: la sesión se cerró sin pasar por «Salir» y todavía quedan galletas de pruebas. Si no, el nombre del alumno
 * simulado, o null en la sala.
 */
export function modoPrueba(galletas: { name: string; value: string }[]): null | "boton" | "terminar" | { nombre: string | null } {
  const valor = (nombre: string) => galletas.find(({ name }) => name === nombre)?.value;
  const franja = valor(GALLETA_FRANJA);
  const simulada = franja || valor(GALLETA_PROPIA);
  if (!simulada && !valor(GALLETA_BOTON)) return null;
  if (!galletas.some(({ name, value }) => value && /^sb-.+-auth-token(\.\d+)?$/.test(name))) return "terminar";
  if (!simulada) return "boton";
  return { nombre: franja && franja !== SALA ? franja : null };
}

/** Las conversaciones, de la más reciente a la más antigua, con sus mensajes en orden. La base los da del más nuevo al más antiguo. */
export function porConversacion(turnos: TurnoSimulado[]): TurnoSimulado[][] {
  const sesiones = new Map<string, TurnoSimulado[]>();
  for (const turno of turnos) sesiones.set(turno.sesion_id, [turno, ...(sesiones.get(turno.sesion_id) ?? [])]);
  return [...sesiones.values()];
}
