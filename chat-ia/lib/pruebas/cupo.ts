import type { Turno } from "@/lib/semaforo";

/** Cupo sin cola para las pruebas de rutas: entra o no entra enseguida, y avisa a quién se le tomó y soltó. */
export function cupoFalso(tomar: (usuario?: string) => boolean = () => true, soltar: (usuario?: string) => void = () => {}) {
  return {
    pedir(usuario?: string): Turno {
      const entra = tomar(usuario);
      return { entrada: Promise.resolve(entra), delante: () => null, soltar: () => { if (entra) soltar(usuario); } };
    },
  };
}
