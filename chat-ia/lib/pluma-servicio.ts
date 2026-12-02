export type FinFlujo = {
  tipo: "fin";
  texto: string;
  pasajes?: { page: number; title: string }[];
  latencia_ms?: number;
  prueba?: unknown;
};

export function usarServidor(): boolean {
  return process.env.PLUMA_SERVIDOR === "1";
}

export async function abrirFlujo(
  _entrada: string,
  _signal: AbortSignal,
): Promise<{ cuerpo: ReadableStream<Uint8Array>; fin: Promise<FinFlujo> }> {
  throw new Error("El servidor de Pluma no está en esta fase. PLUMA_SERVIDOR debe quedar apagado.");
}
