import type { ChildProcess } from "node:child_process";
import path from "node:path";

// Apunta pluma-servicio al doble de Node en vez de servidor_pluma.py.
type Estado = { hijo: ChildProcess | null; base: string; arrancando: Promise<string> | null };
const global_ = globalThis as typeof globalThis & { __plumaServidor?: Estado };

export function usarDoble(): void {
  process.env.PLUMA_PYTHON = process.execPath;
  process.env.PLUMA_SERVIDOR_SCRIPT = path.resolve(__dirname, "doble-pluma.mjs");
  process.env.PLUMA_SERVIDOR = "1";
}

export function estado(): Estado {
  return (global_.__plumaServidor ??= { hijo: null, base: "", arrancando: null });
}

export function apagarDoble(): void {
  const s = estado();
  s.hijo?.kill();
  s.hijo = null;
  s.base = "";
  s.arrancando = null;
}

export async function salud(base = estado().base): Promise<{ pid: number; activos: number; maximo: number }> {
  const res = await fetch(`${base}/health`);
  return (await res.json()) as { pid: number; activos: number; maximo: number };
}

export async function liberar(clave: string): Promise<void> {
  await fetch(`${estado().base}/liberar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ clave }),
  });
}

export function entrada(modo: string): string {
  return JSON.stringify({ messages: [{ role: "user", content: modo }], prueba: null });
}
