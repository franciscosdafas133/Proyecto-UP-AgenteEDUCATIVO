// Cupos por servidor con cola de espera: quien no tiene lugar espera su turno, en orden de llegada.

type Pendiente = { entrar: () => void };
type Cuenta = { enCurso: number; cola: Pendiente[]; porUsuario: Map<string, number> };

// En Next cada ruta puede cargar su propia copia del módulo (práctica, quiz y foto comparten cupo):
// la cuenta vive en globalThis para que el tope valga para todo el servidor.
const global_ = globalThis as typeof globalThis & { __plumaCupos?: Record<string, Cuenta> };

// config.py lee las mismas variables con los mismos valores por defecto y de ahí saca sus grupos de hilos.
// tareas/comprobar_capacidad.py falla si no coinciden.
export const CUPOS = { PLUMA_CUPO_CHAT: 40, PLUMA_CUPO_PRACTICA: 40 } as const;

export function cupoDe(nombre: keyof typeof CUPOS): number {
  const crudo = process.env[nombre]?.trim() ?? "";
  return /^[1-9][0-9]{0,3}$/.test(crudo) ? Number(crudo) : CUPOS[nombre];
}

/** Cuánto espera alguien en la cola antes de recibir «Hay muchas consultas». */
export function esperaMs(): number {
  const crudo = process.env.PLUMA_ESPERA_CUPO_MS?.trim() ?? "";
  return /^[0-9]{1,6}$/.test(crudo) ? Number(crudo) : 60_000;
}

/** El lugar de un pedido: en curso o en la cola. `soltar` lo libera una sola vez, esté donde esté. */
export type Turno = {
  /** true: tiene lugar. false: venció la espera, o el alumno se fue o soltó el turno antes de entrar. */
  entrada: Promise<boolean>;
  /** Cuántos hay delante en la cola; null si ya no espera. */
  delante: () => number | null;
  soltar: () => void;
};

export function crearSemaforo(nombre: string, maximo: () => number, porUsuario = Infinity) {
  const cuenta: Cuenta = ((global_.__plumaCupos ??= {})[nombre] ??= { enCurso: 0, cola: [], porUsuario: new Map() });

  /** null: el alumno ya tiene en curso o en la cola todos los pedidos que le tocan. */
  function pedir(usuario?: string, signal?: AbortSignal): Turno | null {
    const suyos = usuario === undefined ? 0 : cuenta.porUsuario.get(usuario) ?? 0;
    if (suyos >= porUsuario) return null;
    if (usuario !== undefined) cuenta.porUsuario.set(usuario, suyos + 1);

    let estado: "espera" | "dentro" | "fuera" = "espera";
    let reloj: ReturnType<typeof setTimeout> | undefined;
    const { promise: entrada, resolve } = Promise.withResolvers<boolean>();
    const pendiente: Pendiente = {
      entrar() {
        estado = "dentro";
        clearTimeout(reloj);
        signal?.removeEventListener("abort", soltar);
        resolve(true);
      },
    };
    function soltar(): void {
      if (estado === "fuera") return;
      const estaba = estado;
      estado = "fuera";
      clearTimeout(reloj);
      signal?.removeEventListener("abort", soltar);
      if (usuario !== undefined) {
        const quedan = (cuenta.porUsuario.get(usuario) ?? 0) - 1;
        if (quedan > 0) cuenta.porUsuario.set(usuario, quedan);
        else cuenta.porUsuario.delete(usuario);
      }
      if (estaba === "espera") {
        const lugar = cuenta.cola.indexOf(pendiente);
        if (lugar >= 0) cuenta.cola.splice(lugar, 1);
        resolve(false);
        return;
      }
      // El lugar pasa directo al primero de la cola: nadie que llegue ahora se le adelanta.
      const siguiente = cuenta.cola.shift();
      if (siguiente) siguiente.entrar();
      else cuenta.enCurso -= 1;
    }

    if (signal?.aborted) soltar();
    else if (cuenta.enCurso < maximo()) {
      cuenta.enCurso += 1;
      pendiente.entrar();
    } else {
      cuenta.cola.push(pendiente);
      signal?.addEventListener("abort", soltar);
      reloj = setTimeout(soltar, esperaMs());
    }
    return {
      entrada,
      delante: () => (estado === "espera" ? cuenta.cola.indexOf(pendiente) : null),
      soltar,
    };
  }

  return { pedir, enCurso: () => cuenta.enCurso, enCola: () => cuenta.cola.length };
}
