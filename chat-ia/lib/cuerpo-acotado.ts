// Lee el cuerpo de un pedido sin pasar de un tope de bytes (y, si se pide, de un plazo).
// req.json() lee todo lo que llegue: un cuerpo enorme ocupa memoria antes de validar nada.
// Un 413 en chat, foto, práctica o quiz queda en intentos_seguridad (T15), sin el cuerpo.
import { registrarIntentoSesion, type RutaIntento } from "@/lib/registro-seguridad";

const RUTAS_REGISTRADAS = /^\/api\/(chat|foto|practica|quiz)\/?$/;

function registrarTamano(req: Request) {
  let ruta: RutaIntento | undefined;
  try {
    ruta = RUTAS_REGISTRADAS.exec(new URL(req.url).pathname)?.[1] as RutaIntento | undefined;
  } catch {
    return;
  }
  if (ruta) void registrarIntentoSesion("tamano", ruta);
}

export const MAX_CUERPO_JSON = 64 * 1024;

export type LecturaAcotada = { ok: true; bytes: Buffer } | { ok: false; status: 400 | 408 | 413 };
export type JsonAcotado = { ok: true; body: unknown } | { ok: false; status: 400 | 408 | 413 };

export async function leerAcotado(req: Request, maximo: number, plazoMs?: number): Promise<LecturaAcotada> {
  const largoDeclarado = Number(req.headers.get("content-length"));
  if (Number.isFinite(largoDeclarado) && largoDeclarado > maximo) {
    registrarTamano(req);
    return { ok: false, status: 413 };
  }
  const lector = req.body?.getReader();
  if (!lector) return { ok: true, bytes: Buffer.alloc(0) };
  const partes: Uint8Array[] = [];
  let largo = 0;
  let vencido = false;
  const reloj = plazoMs ? setTimeout(() => {
    vencido = true;
    lector.cancel().catch(() => {});
  }, plazoMs) : undefined;
  try {
    for (;;) {
      const { done, value } = await lector.read();
      if (vencido) return { ok: false, status: 408 };
      if (done) break;
      largo += value.byteLength;
      if (largo > maximo) {
        await lector.cancel();
        registrarTamano(req);
        return { ok: false, status: 413 };
      }
      partes.push(value);
    }
  } catch {
    return { ok: false, status: vencido ? 408 : 400 };
  } finally {
    clearTimeout(reloj);
    lector.releaseLock();
  }
  return { ok: true, bytes: Buffer.concat(partes, largo) };
}

export async function leerJsonAcotado(req: Request, maximo = MAX_CUERPO_JSON, plazoMs?: number): Promise<JsonAcotado> {
  const leido = await leerAcotado(req, maximo, plazoMs);
  if (!leido.ok) return leido;
  try {
    return { ok: true, body: JSON.parse(leido.bytes.toString("utf8")) };
  } catch {
    return { ok: false, status: 400 };
  }
}

export const DEMASIADO_GRANDE = "El pedido es demasiado grande.";
