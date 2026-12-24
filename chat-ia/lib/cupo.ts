import type { Turno } from "@/lib/semaforo";
import { CABECERA_ESPERA, type LineaEspera } from "@/lib/semaforo-cliente";

// Un cupo tomado se libera una sola vez, aunque varias salidas (fin, error, cancelación,
// el finally de la ruta) intenten soltarlo. En modo persistente la ruta devuelve la
// respuesta HTTP mientras Python sigue transmitiendo: el cupo pasa al cuerpo y se libera
// cuando el cuerpo termina, falla o se cancela, no al devolver las cabeceras.
export type Cupo = {
  // Entrega el cupo al cuerpo de la respuesta; desde ahí lo libera el propio cuerpo.
  retener: (respuesta: Response) => Response;
  // Libera el cupo si nadie lo retuvo (para el finally de la ruta).
  soltarSiLibre: () => void;
};

export function cupoUnico(soltar: () => void): Cupo {
  let suelto = false;
  let retenido = false;
  const soltarUnaVez = () => {
    if (suelto) return;
    suelto = true;
    soltar();
  };
  return {
    retener(respuesta) {
      if (retenido || suelto || !respuesta.body) return respuesta;
      retenido = true;
      const lector = respuesta.body.getReader();
      const cuerpo = new ReadableStream<Uint8Array>({
        async start(controller) {
          try {
            while (true) {
              const { done, value } = await lector.read();
              if (done) break;
              controller.enqueue(value);
            }
            controller.close();
          } catch (err) {
            controller.error(err);
          } finally {
            soltarUnaVez();
          }
        },
        async cancel(motivo) {
          soltarUnaVez();
          await lector.cancel(motivo);
        },
      });
      return new Response(cuerpo, { status: respuesta.status, statusText: respuesta.statusText, headers: respuesta.headers });
    },
    soltarSiLibre() {
      if (!retenido) soltarUnaVez();
    },
  };
}

export const OCUPADA = "Hay muchas consultas en este momento. Intenta en unos segundos.";
const REVISAR_COLA_MS = 1_000;
// Aunque el puesto no cambie, se repite: así ningún intermediario corta la conexión por silencio.
const REPETIR_PUESTO_MS = 10_000;

/** Atiende el pedido cuando le toca su turno y suelta el lugar una sola vez, pase lo que pase.
 *
 * Con lugar, responde como siempre. Sin lugar, el navegador que mandó x-espera ve su puesto en la cola mientras
 * espera (lib/semaforo-cliente.ts); los demás reciben la respuesta cuando les toca. Si el alumno cierra la página,
 * deja la cola. `ocupada`: qué responder si vence la espera. `fallo`: qué responder si `atender` lanza un error. */
export async function conTurno(
  req: Request,
  turno: Turno,
  atender: (cupo: Cupo) => Promise<Response>,
  { ocupada = () => new Response(OCUPADA, { status: 429 }), fallo }: { ocupada?: () => Response; fallo?: () => Response } = {},
): Promise<Response> {
  const responder = async (): Promise<Response> => {
    if (!(await turno.entrada)) return req.signal.aborted ? new Response(null, { status: 499 }) : ocupada();
    const cupo = cupoUnico(turno.soltar);
    try {
      return await atender(cupo);
    } catch (error) {
      if (!fallo) throw error;
      return fallo();
    } finally {
      cupo.soltarSiLibre();
    }
  };
  if (turno.delante() === null || !req.headers.has(CABECERA_ESPERA)) return responder();

  const encoder = new TextEncoder();
  let cerrado = false;
  let reloj: ReturnType<typeof setInterval> | undefined;
  let lector: ReadableStreamDefaultReader<Uint8Array> | undefined;
  const cuerpo = new ReadableStream<Uint8Array>({
    async start(controller) {
      const linea = (dato: LineaEspera) => controller.enqueue(encoder.encode(`${JSON.stringify(dato)}\n`));
      let ultimo = -1;
      let dicho = 0;
      const decirPuesto = () => {
        const delante = turno.delante();
        if (delante === null || (delante === ultimo && Date.now() - dicho < REPETIR_PUESTO_MS)) return;
        ultimo = delante;
        dicho = Date.now();
        linea({ tipo: "espera", delante });
      };
      decirPuesto();
      reloj = setInterval(decirPuesto, REVISAR_COLA_MS);
      let respuesta: Response;
      try {
        respuesta = await responder();
      } catch (error) {
        console.error("cola", error instanceof Error ? error.name : "error");
        respuesta = new Response(null, { status: 500 });
      } finally {
        clearInterval(reloj);
      }
      lector = respuesta.body?.getReader();
      if (cerrado) {
        await lector?.cancel();
        return;
      }
      linea({ tipo: "entra", status: respuesta.status, cabeceras: Object.fromEntries(respuesta.headers) });
      try {
        while (lector) {
          const { done, value } = await lector.read();
          if (done) break;
          if (!cerrado) controller.enqueue(value);
        }
        if (!cerrado) controller.close();
      } catch (error) {
        if (!cerrado) controller.error(error);
      }
    },
    async cancel(motivo) {
      cerrado = true;
      clearInterval(reloj);
      // En la cola, deja su lugar. Ya dentro, lo suelta el cuerpo de la respuesta o el final de `responder`.
      if (turno.delante() !== null) turno.soltar();
      await lector?.cancel(motivo);
    },
  });
  return new Response(cuerpo, {
    headers: { "Content-Type": "application/x-ndjson; charset=utf-8", "Cache-Control": "no-store", [CABECERA_ESPERA]: "1" },
  });
}
