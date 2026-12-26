// Lo que la página y el servidor acuerdan para esperar en la cola (lib/cupo.ts, conTurno).
// Quien manda la cabecera x-espera y no tiene lugar recibe enseguida líneas JSON con su puesto; cuando entra, una
// línea con el estado y las cabeceras de la respuesta de siempre y, detrás, su cuerpo tal cual.
export const CABECERA_ESPERA = "x-espera";

export type LineaEspera =
  | { tipo: "espera"; delante: number }
  | { tipo: "entra"; status: number; cabeceras: Record<string, string> };

export function textoEspera(delante: number): string {
  return delante === 0
    ? "Hay muchos alumnos usando EDÜKA. Eres el siguiente de la cola: no cierres ni vuelvas a enviar."
    : `Hay muchos alumnos usando EDÜKA. Estás en la cola, con ${delante} delante: no cierres ni vuelvas a enviar.`;
}

/** fetch que avisa el puesto en la cola (null cuando entra). Devuelve la respuesta de siempre. */
export async function pedirConEspera(
  ruta: string, opciones: RequestInit & { headers?: Record<string, string> }, alEsperar: (delante: number | null) => void,
): Promise<Response> {
  const res = await fetch(ruta, { ...opciones, headers: { ...opciones.headers, [CABECERA_ESPERA]: "1" } });
  if (!res.headers.has(CABECERA_ESPERA) || !res.body) return res;
  const lector = res.body.getReader();
  let pendiente = new Uint8Array();
  try {
    for (;;) {
      const corte = pendiente.indexOf(10);
      if (corte < 0) {
        const { done, value } = await lector.read();
        if (done) throw new Error("La conexión se cortó mientras esperabas. Vuelve a intentarlo.");
        const junto = new Uint8Array(pendiente.length + value.length);
        junto.set(pendiente);
        junto.set(value, pendiente.length);
        pendiente = junto;
        continue;
      }
      const linea = JSON.parse(new TextDecoder().decode(pendiente.subarray(0, corte))) as LineaEspera;
      pendiente = pendiente.slice(corte + 1);
      if (linea.tipo === "espera") {
        alEsperar(linea.delante);
        continue;
      }
      const resto = pendiente;
      const cuerpo = new ReadableStream<Uint8Array>({
        start(controller) {
          if (resto.length) controller.enqueue(resto);
        },
        async pull(controller) {
          const { done, value } = await lector.read();
          if (done) controller.close();
          else controller.enqueue(value);
        },
        cancel: (motivo) => lector.cancel(motivo),
      });
      return new Response(cuerpo, { status: linea.status, headers: linea.cabeceras });
    }
  } catch (error) {
    await lector.cancel().catch(() => {});
    throw error;
  } finally {
    alEsperar(null);
  }
}
