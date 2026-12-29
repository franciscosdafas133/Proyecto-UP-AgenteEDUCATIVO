import { z } from "zod";
import { esOmitidoQuiz } from "./metricas-panel";
import { SIN_TEMA, temaPorId, type Tema } from "./temas";

export type QuizPorTema = { tema: Tema; respuestas: number; aciertos: number };

const registro = z.record(z.string(), z.unknown());
const intento = z.object({
  entregado: z.boolean().optional(),
  resultados: z.array(z.unknown()),
  respuestas: registro,
  secciones: z.unknown().optional(),
});
const resultado = z.object({
  id: z.string(), tema: z.string(), puntos: z.number(), maximo: z.number().positive(),
  pendiente: z.unknown().optional(), explicacion: z.string().nullish().catch(null),
});
const conUsos = z.object({ id: z.string(), usa: z.array(z.string()) });
const seccion = z.object({ items: z.array(z.unknown()) });

/** Los temas que usa cada pregunta («tema» o «tema:subtema» en el banco), por id. Solo los trae el ejercicio guardado. */
function usosPorPregunta(secciones: unknown): Map<string, string[]> {
  const items = (Array.isArray(secciones) ? secciones : []).flatMap((s) => seccion.safeParse(s).data?.items ?? []);
  return new Map(items.flatMap((item) => {
    const leido = conUsos.safeParse(item);
    return leido.success ? [[leido.data.id, leido.data.usa.map((uso) => uso.split(":")[0])] as const] : [];
  }));
}

/**
 * Respuestas y aciertos por tema en quizzes guardados.
 *
 * Entrada: la columna `estado` de cada fila de `quiz_intentos`, sin validar. Quien llama ya eligió de qué alumnos son.
 * Salida: una fila por tema con al menos una respuesta, en el orden en que aparece.
 *
 * - Acierto es el puntaje completo, igual que «✓ Correcto» en el resultado del quiz. Un puntaje parcial («~ A medias»)
 *   cuenta como respuesta y no como acierto.
 * - No cuentan los quizzes sin entregar, las preguntas pendientes de corregir ni las que quedaron en blanco.
 * - Una pregunta de «repaso» cuenta una vez en cada tema que usa; si no dice cuáles, no cuenta.
 * - Un intento o un resultado ilegible se salta sin afectar a los demás.
 */
export function quizPorTema(estados: unknown[]): QuizPorTema[] {
  const filas = new Map<string, QuizPorTema>();
  for (const estado of estados) {
    const leido = intento.safeParse(estado);
    // Los quizzes viejos no traen `entregado`: ahí basta con que tengan resultados.
    if (!leido.success || leido.data.entregado === false) continue;
    const { resultados, respuestas, secciones } = leido.data;
    const usos = usosPorPregunta(secciones);
    for (const crudo of resultados) {
      const { data: r } = resultado.safeParse(crudo);
      if (!r || r.pendiente) continue;
      const respuesta = respuestas[r.id] as Record<string, unknown> | null | undefined;
      if (esOmitidoQuiz({ respuesta, explicacion: r.explicacion })) continue;
      const ids = r.tema === "repaso" ? new Set(usos.get(r.id)) : [r.tema];
      for (const id of ids) {
        const tema = temaPorId(id);
        if (!tema || tema.id === SIN_TEMA.id || tema.id === "repaso") continue;
        const fila = filas.get(id) ?? { tema, respuestas: 0, aciertos: 0 };
        fila.respuestas += 1;
        if (r.puntos >= r.maximo) fila.aciertos += 1;
        filas.set(id, fila);
      }
    }
  }
  return [...filas.values()];
}
