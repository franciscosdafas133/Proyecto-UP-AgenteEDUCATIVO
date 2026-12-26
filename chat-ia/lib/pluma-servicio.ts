import { spawn, type ChildProcess } from "node:child_process";
import path from "node:path";
import { createInterface } from "node:readline";
import type { Readable } from "node:stream";
import { entornoPython } from "@/lib/entorno-python";
import { plazoMs } from "@/lib/pluma-proceso";
import { REEMPLAZO } from "@/lib/reemplazo";
import { lineasNDJSON } from "@/lib/flujo-chat";

export type FinFlujo = {
  tipo: "fin";
  estado: "ok";
  texto: string;
  pasajes?: { page: number; title: string }[];
  latencia_ms?: number;
  prueba?: unknown;
  politica?: string;
} | {
  tipo: "fin";
  estado: "cortado";
  texto?: string;
  pasajes?: { page: number; title: string }[];
  latencia_ms?: number;
  prueba?: unknown;
  politica?: string;
} | { tipo: "fin"; estado: "error" };

type EventoFlujo =
  | { tipo: "trozo" | "reemplazo"; texto: string }
  | FinFlujo;

// Un solo proceso Python por servidor de Node. En Next cada ruta puede cargar su propia copia
// de este módulo (lo hacen /api/chat y /api/ready), por eso el estado vive en globalThis.
type Estado = { hijo: ChildProcess | null; base: string; arrancando: Promise<string> | null };
const global_ = globalThis as typeof globalThis & { __plumaServidor?: Estado };
const s: Estado = (global_.__plumaServidor ??= { hijo: null, base: "", arrancando: null });

export function usarServidor(): boolean {
  return process.env.PLUMA_SERVIDOR === "1";
}

export function motorListo(): boolean {
  const { hijo, base } = s;
  return Boolean(base && hijo && !hijo.killed && hijo.exitCode === null && hijo.signalCode === null);
}

export function leerEvento(linea: string): EventoFlujo | null {
  const limpia = linea.trim();
  if (!limpia) return null;
  const dato = JSON.parse(limpia) as EventoFlujo;
  if (dato?.tipo === "trozo" || dato?.tipo === "reemplazo") {
    if (typeof dato.texto === "string") return dato;
  } else if (dato?.tipo === "fin") {
    if (dato.estado === "error" || dato.estado === "cortado") return dato;
    if (dato.estado === "ok" && typeof dato.texto === "string") return dato;
  }
  throw new Error("evento");
}

function pythonBin(): string {
  return process.env.PLUMA_PYTHON ?? (process.platform === "win32" ? "python" : "python3");
}

function scriptServidor(): string {
  return (
    process.env.PLUMA_SERVIDOR_SCRIPT ??
    path.resolve(process.cwd(), "..", "workflow/arquitectura/material/servidor_pluma.py")
  );
}

// Lo demás que escribe Python puede llevar texto del ejercicio: a los registros solo pasa esta línea exacta.
const FALLO_PROVEEDOR = /^openai: (fallo|recuperado) modelo=[\w.:-]{1,60} tipo=[a-z]{1,20} reintento=(si|no)$/;

export function registrarFallos(salida: Readable): void {
  createInterface({ input: salida }).on("line", (linea) => {
    if (FALLO_PROVEEDOR.test(linea)) console.error(linea);
  });
}

function arrancar(): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = spawn(pythonBin(), [scriptServidor()], {
      stdio: ["ignore", "pipe", "pipe"],
      env: entornoPython(process.env, {
        PLUMA_PUERTO: process.env.PLUMA_PUERTO ?? "0",
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
      }),
    });
    let stdout = "";
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error("arranque"));
    }, plazoMs());
    child.stdout?.on("data", (chunk: Buffer) => {
      stdout += chunk.toString();
      const hallado = stdout.match(/PUERTO (\d+)/);
      if (!hallado) return;
      clearTimeout(timer);
      s.hijo = child;
      s.base = `http://127.0.0.1:${hallado[1]}`;
      resolve(s.base);
    });
    if (child.stderr) registrarFallos(child.stderr);
    child.on("error", (err) => {
      clearTimeout(timer);
      reject(err);
    });
    child.on("exit", (code, signal) => {
      // Antes de anunciar el puerto, cualquier salida (código 0 o señal) cuelga
      // el arranque hasta el plazo. Se rechaza ya para que el siguiente intento relance.
      const sinPuerto = !s.base || s.hijo !== child;
      if (s.hijo === child) {
        s.hijo = null;
        s.base = "";
      }
      if (sinPuerto) {
        clearTimeout(timer);
        console.error("pluma servidor", code ?? signal);
        reject(new Error("arranque"));
      }
    });
  });
}

export async function asegurarServidor(): Promise<string> {
  if (s.hijo && s.hijo.exitCode === null && s.base) return s.base;
  if (!s.arrancando) {
    const pendiente = arrancar().finally(() => {
      if (s.arrancando === pendiente) s.arrancando = null;
    });
    s.arrancando = pendiente;
  }
  return s.arrancando;
}

const PLAZO_SALUD_MS = 5_000;

// Reinicia solo ante un fallo confirmado del proceso al que se conectó la petición: si ya
// lo reemplazó otro, no se toca el nuevo; si aún responde /health (p. ej. estaba lento y
// venció el plazo), sigue atendiendo a los demás.
async function reiniciarSiCayo(hijo: ChildProcess | null, base: string): Promise<void> {
  if (!hijo || s.hijo !== hijo || s.base !== base) return;
  if (hijo.exitCode === null && hijo.signalCode === null) {
    try {
      const salud = await fetch(`${base}/health`, { signal: AbortSignal.timeout(PLAZO_SALUD_MS) });
      await salud.body?.cancel();
      if (salud.ok) return;
    } catch {
      // Sin respuesta: el proceso cayó o quedó colgado.
    }
  }
  if (s.hijo !== hijo) return;
  console.error("pluma servidor: reinicio");
  hijo.kill();
  s.hijo = null;
  s.base = "";
}

export async function abrirFlujo(
  entrada: string,
  signal: AbortSignal,
): Promise<{ cuerpo: ReadableStream<Uint8Array>; fin: Promise<FinFlujo> }> {
  const url = await asegurarServidor();
  const hijo = s.hijo;
  const control = new AbortController();
  const timer = setTimeout(() => control.abort(), plazoMs());
  const alAbortar = () => control.abort();
  if (signal.aborted) control.abort();
  signal.addEventListener("abort", alAbortar);
  let respuesta: Response;
  try {
    respuesta = await fetch(`${url}/v1/flujo`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: entrada,
      signal: control.signal,
    });
  } catch (err) {
    clearTimeout(timer);
    signal.removeEventListener("abort", alAbortar);
    // Si canceló el alumno, se corta solo esta petición: el proceso lo comparten
    // todos los chats, la práctica, el quiz y la foto.
    if (!signal.aborted) await reiniciarSiCayo(hijo, url);
    throw err;
  }
  if (!respuesta.ok || !respuesta.body) {
    clearTimeout(timer);
    signal.removeEventListener("abort", alAbortar);
    console.error("pluma flujo", respuesta.status);
    throw new Error("flujo");
  }
  return decodificarFlujo(respuesta.body, () => {
    clearTimeout(timer);
    signal.removeEventListener("abort", alAbortar);
  });
}

export function decodificarFlujo(origen: ReadableStream<Uint8Array>, liberar = () => {}) {
  const { promise: fin, resolve } = Promise.withResolvers<FinFlujo>();
  const encoder = new TextEncoder();
  const cuerpo = new ReadableStream<Uint8Array>({
    async start(controller) {
      let terminal: FinFlujo = { tipo: "fin", estado: "cortado" };
      try {
        for await (const linea of lineasNDJSON(origen)) {
          let evento: EventoFlujo | null;
          try {
            evento = leerEvento(linea);
          } catch {
            terminal = { tipo: "fin", estado: "error" };
            break;
          }
          if (!evento) continue;
          if (evento.tipo === "fin") {
            terminal = evento;
            break;
          }
          const prefijo = evento.tipo === "reemplazo" ? REEMPLAZO : "";
          controller.enqueue(encoder.encode(prefijo + evento.texto));
        }
      } catch {
        // Si se corta el transporte, se conserva el texto que ya llegó.
      } finally {
        resolve(terminal);
        liberar();
      }
      try {
        controller.close();
      } catch {
        // El cliente ya cerró el cuerpo: el terminal igual quedó resuelto.
      }
    },
  });
  return { cuerpo, fin };
}

// Llamada corta con respuesta JSON (práctica socrática). Sin streaming.
export async function pedirJSON(ruta: string, cuerpo: unknown, signal: AbortSignal, plazo = plazoMs()): Promise<unknown> {
  const url = await asegurarServidor();
  const control = new AbortController();
  const timer = setTimeout(() => control.abort(), plazo);
  const alAbortar = () => control.abort();
  if (signal.aborted) control.abort();
  signal.addEventListener("abort", alAbortar);
  try {
    const respuesta = await fetch(`${url}${ruta}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
      signal: control.signal,
    });
    if (!respuesta.ok) throw new Error(`servidor ${respuesta.status}`);
    return await respuesta.json();
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", alAbortar);
  }
}
