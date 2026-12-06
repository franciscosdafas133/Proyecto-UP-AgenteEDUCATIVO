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
