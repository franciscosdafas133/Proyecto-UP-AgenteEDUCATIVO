import { spawn } from "node:child_process";
import path from "node:path";

export const runtime = "nodejs";
export const maxDuration = 120;

const SCRIPT = path.resolve(
  process.cwd(),
  "..",
  "workflow/arquitectura/material/etiquetar.py",
);

export async function POST(request: Request) {
  const secreto = process.env.ETIQUETAR_SECRETO ?? "";
  if (!secreto || request.headers.get("x-cron-secret") !== secreto) {
    return new Response("No autorizado", { status: 401 });
  }
  const python = process.platform === "win32" ? "python" : "python3";
  const child = spawn(python, [SCRIPT], { stdio: ["ignore", "pipe", "pipe"] });
  let stderr = "";
  child.stderr.on("data", (chunk) => {
    stderr += chunk.toString();
  });
  const code: number = await new Promise((resolve) => child.on("close", resolve));
  if (code !== 0) return new Response(stderr || `Salió con código ${code}`, { status: 500 });
  return new Response("etiquetado", { status: 200 });
}
