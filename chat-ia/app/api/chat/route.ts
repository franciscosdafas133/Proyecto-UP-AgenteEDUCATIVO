// La burbuja sigue siendo un solo texto. Antes de redactarlo, el recuperador
// trae los pasajes del material y Pluma Académica escribe con ese estilo.

import { spawn } from "node:child_process";
import path from "node:path";

export const runtime = "nodejs";
export const maxDuration = 60;

// Ruta relativa a la raíz del repositorio. Next corre con cwd = chat-ia, así que
// el script queda en ../workflow/... dentro del mismo artefacto desplegado.
// PLUMA_SCRIPT permite apuntar a otra ruta sin tocar el código.
const RESPONDER =
  process.env.PLUMA_SCRIPT ??
  path.resolve(process.cwd(), "..", "workflow/arquitectura/material/responder_pluma.py");

type ChatMessage = { role: "user" | "assistant"; content: string };

const textHeaders = {
  "Content-Type": "text/plain; charset=utf-8",
  "Cache-Control": "no-cache",
};

export async function POST(req: Request) {
  let messages: ChatMessage[];
  try {
    ({ messages } = await req.json());
    if (!Array.isArray(messages)) throw new Error();
  } catch {
    return new Response("Cuerpo inválido", { status: 400 });
  }

  try {
    return await pluma(messages, req.signal);
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Error desconocido";
    return new Response(msg, { status: 500 });
  }
}

function pluma(messages: ChatMessage[], signal: AbortSignal) {
  const child = spawn("python3", [RESPONDER], { stdio: ["pipe", "pipe", "pipe"] });
  let stdout = "";
  let stderr = "";
  child.stdout.on("data", (chunk) => {
    stdout += chunk.toString();
  });
  child.stderr.on("data", (chunk) => {
    stderr += chunk.toString();
  });
  child.stdin.write(JSON.stringify({ messages }));
  child.stdin.end();
  const closed: Promise<number> = new Promise((resolve) => child.on("close", resolve));
  signal.addEventListener("abort", () => child.kill());

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      const code = await closed;
      if (signal.aborted) {
        controller.close();
        return;
      }
      if (code !== 0 || !stdout.trim()) {
        controller.error(new Error(stderr.trim() || `El recuperador salió con código ${code}`));
        return;
      }
      const tokens = stdout.match(/\S+\s*|\s+/g) ?? [stdout];
      for (const token of tokens) {
        if (signal.aborted) break;
        controller.enqueue(encoder.encode(token));
        await new Promise((r) => setTimeout(r, 12));
      }
      controller.close();
    },
  });
  return new Response(stream, { headers: textHeaders });
}
