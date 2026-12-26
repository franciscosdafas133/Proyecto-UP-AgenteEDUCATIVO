import { spawn, type ChildProcess } from "node:child_process";
import { entornoPython } from "@/lib/entorno-python";
import { crearSemaforo, cupoDe } from "@/lib/semaforo";

// Sin el proceso persistente cada pregunta lanza un Python que carga el índice: más de dos no caben en memoria.
const SIN_SERVIDOR = 2;
// Un chat por alumno: nadie ocupa el lugar de los demás.
export const cupoChat = crearSemaforo(
  "chat",
  () => (process.env.PLUMA_SERVIDOR === "1" ? cupoDe("PLUMA_CUPO_CHAT") : SIN_SERVIDOR),
  1,
);

export function plazoMs(): number {
  const pedido = Number(process.env.PLUMA_PLAZO_MS ?? 100_000);
  return Number.isFinite(pedido) && pedido > 0 ? pedido : 100_000;
}

const TOPE_STDOUT = 1_000_000;

export type SalidaPython = {
  code: number | null;
  stdout: string;
  stderr: string;
  errorArranque?: string;
};

export function ejecutarPython(script: string, entrada: string, signal: AbortSignal): Promise<SalidaPython> {
  if (signal.aborted) {
    return Promise.resolve({ code: null, stdout: "", stderr: "", errorArranque: "abortado" });
  }
  const python = process.env.PLUMA_PYTHON ?? (process.platform === "win32" ? "python" : "python3");
  return new Promise((resolve) => {
    let child: ChildProcess;
    try {
      // Sin esto, Python en Windows lee y escribe en cp1252 y las tildes llegan como «�».
      child = spawn(python, [script], {
        stdio: ["pipe", "pipe", "pipe"],
        env: entornoPython(process.env, { PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" }),
      });
    } catch (err) {
      resolve({
        code: null,
        stdout: "",
        stderr: "",
        errorArranque: err instanceof Error ? err.message : "arranque",
      });
      return;
    }
    let stdout = "";
    let stderr = "";
    let settled = false;
    const finish = (code: number | null, errorArranque?: string) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      signal.removeEventListener("abort", alAbortar);
      resolve({ code, stdout, stderr, errorArranque });
    };
    const alAbortar = () => {
      child.stdin?.destroy();
      child.kill("SIGKILL");
    };
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
    }, plazoMs());
    child.on("error", (err) => finish(null, err.message));
    // setEncoding no parte una letra con tilde que quede entre dos trozos.
    child.stdout?.setEncoding("utf8");
    child.stderr?.setEncoding("utf8");
    child.stdout?.on("data", (chunk: string) => {
      const queda = TOPE_STDOUT - stdout.length;
      if (queda > 0) stdout += chunk.slice(0, queda);
    });
    child.stderr?.on("data", (chunk: string) => {
      const queda = 8_000 - stderr.length;
      if (queda > 0) stderr += chunk.slice(0, queda);
    });
    signal.addEventListener("abort", alAbortar);
    child.stdin?.on("error", () => {});
    if (signal.aborted) {
      child.stdin?.destroy();
      child.kill("SIGKILL");
    } else {
      child.stdin?.write(entrada, "utf8");
      child.stdin?.end();
    }
    child.on("close", (code) => finish(code));
  });
}

export function mensajeAlumno(codigo: number | null): string {
  if (codigo === null) return "EDÜKA no pudo empezar. Inténtalo otra vez.";
  return "EDÜKA no pudo responder. Inténtalo otra vez.";
}
