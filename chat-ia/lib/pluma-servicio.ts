import { spawn, type ChildProcess } from "node:child_process";
import path from "node:path";
import { plazoMs } from "@/lib/pluma-proceso";
import { REEMPLAZO } from "@/lib/reemplazo";

export type FinFlujo = {
  tipo: "fin";
  texto: string;
  pasajes?: { page: number; title: string }[];
  latencia_ms?: number;
  prueba?: unknown;
  politica?: string;
  // finishReason de Gemini cuando no es STOP (p. ej. MAX_TOKENS): la respuesta se cortó.
  fin_modelo?: string;
};

type EventoFlujo =
  | { tipo: "trozo"; texto?: string }
  | { tipo: "reemplazo"; texto?: string }
  | FinFlujo
  | { tipo: "error" };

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
  const dato: unknown = JSON.parse(limpia);
  if (!dato || typeof dato !== "object" || !("tipo" in dato)) throw new Error("evento");
  return dato as EventoFlujo;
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

function arrancar(): Promise<string> {
  return new Promise((resolve, reject) => {
    const child = spawn(pythonBin(), [scriptServidor()], {
      stdio: ["ignore", "pipe", "pipe"],
      env: {
        ...process.env,
        PLUMA_PUERTO: process.env.PLUMA_PUERTO ?? "0",
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
      },
    });
    let stdout = "";
    let stderr = "";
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
    child.stderr?.on("data", (chunk: Buffer) => {
      const queda = 300 - stderr.length;
      if (queda > 0) stderr += chunk.toString().slice(0, queda);
    });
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
  let resolver!: (valor: FinFlujo) => void;
  let rechazar!: (error: Error) => void;
  let cerrado = false;
  const fin = new Promise<FinFlujo>((ok, mal) => {
    resolver = ok;
    rechazar = mal;
  });
  // Si la petición se cancela antes de leer el cuerpo nadie espera `fin`: su rechazo no debe quedar suelto.
  fin.catch(() => {});
  const lector = respuesta.body.getReader();
  const decoder = new TextDecoder();
  const encoder = new TextEncoder();
  let pendiente = "";
  const cuerpo = new ReadableStream<Uint8Array>({
    async start(controller) {
      try {
        while (true) {
          const corte = pendiente.indexOf("\n");
          if (corte >= 0) {
            const linea = pendiente.slice(0, corte);
            pendiente = pendiente.slice(corte + 1);
            const evento = leerEvento(linea);
            if (!evento) continue;
            if (evento.tipo === "trozo") controller.enqueue(encoder.encode(evento.texto ?? ""));
            if (evento.tipo === "reemplazo") controller.enqueue(encoder.encode(REEMPLAZO + (evento.texto ?? "")));
            if (evento.tipo === "fin") {
              cerrado = true;
              resolver(evento);
            }
            if (evento.tipo === "error") throw new Error("flujo");
            continue;
          }
          const { done, value } = await lector.read();
          if (done) {
            pendiente += decoder.decode();
            if (pendiente.trim()) {
              const evento = leerEvento(pendiente);
              if (evento?.tipo === "fin") {
                cerrado = true;
                resolver(evento);
              }
            }
            if (!cerrado) rechazar(new Error("flujo"));
            break;
          }
          pendiente += decoder.decode(value, { stream: true });
        }
        controller.close();
      } catch (err) {
        if (!cerrado) rechazar(err instanceof Error ? err : new Error("flujo"));
        controller.error(err);
      } finally {
        clearTimeout(timer);
        signal.removeEventListener("abort", alAbortar);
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
