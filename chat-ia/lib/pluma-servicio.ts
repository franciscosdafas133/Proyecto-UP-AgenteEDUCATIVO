import { spawn, type ChildProcess } from "node:child_process";
import path from "node:path";
import { plazoMs } from "@/lib/pluma-proceso";

export type FinFlujo = {
  tipo: "fin";
  texto: string;
  pasajes?: { page: number; title: string }[];
  latencia_ms?: number;
  prueba?: unknown;
};

type EventoFlujo = { tipo: "trozo"; texto?: string } | FinFlujo | { tipo: "error" };

let hijo: ChildProcess | null = null;
let base = "";
let arrancando: Promise<string> | null = null;

export function usarServidor(): boolean {
  return process.env.PLUMA_SERVIDOR === "1";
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
      env: { ...process.env, PLUMA_PUERTO: process.env.PLUMA_PUERTO ?? "0" },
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
      hijo = child;
      base = `http://127.0.0.1:${hallado[1]}`;
      resolve(base);
    });
    child.stderr?.on("data", (chunk: Buffer) => {
      const queda = 300 - stderr.length;
      if (queda > 0) stderr += chunk.toString().slice(0, queda);
    });
    child.on("error", (err) => {
      clearTimeout(timer);
      reject(err);
    });
    child.on("exit", (code) => {
      if (hijo === child) {
        hijo = null;
        base = "";
      }
      if (code && !base) {
        clearTimeout(timer);
        console.error("pluma servidor", code);
        reject(new Error("arranque"));
      }
    });
  });
}

export async function asegurarServidor(): Promise<string> {
  if (hijo && hijo.exitCode === null && base) return base;
  if (!arrancando) {
    const pendiente = arrancar();
    arrancando = pendiente.finally(() => {
      if (arrancando === pendiente) arrancando = null;
    });
  }
  return arrancando;
}

export async function abrirFlujo(
  entrada: string,
  signal: AbortSignal,
): Promise<{ cuerpo: ReadableStream<Uint8Array>; fin: Promise<FinFlujo> }> {
  const url = await asegurarServidor();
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
    hijo?.kill();
    hijo = null;
    base = "";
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
