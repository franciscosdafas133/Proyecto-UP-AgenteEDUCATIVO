import { ChildProcess, spawn } from "node:child_process";
import { PassThrough } from "node:stream";
import { afterEach, expect, it, vi } from "vitest";
import { asegurarServidor } from "@/lib/pluma-servicio";
import { GET as vivo } from "../health/route";
import { GET as disponible } from "./route";

vi.mock("node:child_process", { spy: true });

function procesoPython() {
  const hijo = new ChildProcess();
  hijo.stdout = new PassThrough();
  hijo.stderr = new PassThrough();
  return hijo;
}

function limpiarMotor() {
  const globalMotor = globalThis as typeof globalThis & {
    __plumaServidor?: { hijo: ChildProcess | null; base: string; arrancando: Promise<string> | null };
  };
  const estado = globalMotor.__plumaServidor;
  if (!estado) return;
  estado.hijo = null;
  estado.base = "";
  estado.arrancando = null;
}

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
  limpiarMotor();
});

it("mantiene la sonda de vida independiente del motor", () => {
  vi.stubEnv("PLUMA_SERVIDOR", "1");
  vi.useFakeTimers();
  const arrancar = vi.mocked(spawn).mockReturnValueOnce(new ChildProcess());

  expect(vivo().status).toBe(200);
  expect(arrancar).not.toHaveBeenCalled();
});

it("responde 503 durante la carga, 200 al anunciar el puerto y 503 al perder el motor", async () => {
  vi.stubEnv("PLUMA_SERVIDOR", "1");
  const hijo = new ChildProcess();
  const salida = new PassThrough();
  hijo.stdout = salida;
  const siguiente = new ChildProcess();
  const salidaSiguiente = new PassThrough();
  siguiente.stdout = salidaSiguiente;
  const arrancar = vi.mocked(spawn).mockReset()
    .mockReturnValueOnce(hijo)
    .mockReturnValueOnce(siguiente);
  vi.useFakeTimers();

  expect(disponible().status).toBe(503);
  expect(disponible().status).toBe(503);
  expect(arrancar).toHaveBeenCalledTimes(1);

  const arranque = asegurarServidor();
  salida.write("PUERTO 3015\n");
  await arranque;
  expect(disponible().status).toBe(200);

  hijo.emit("exit", null, "SIGKILL");
  expect(disponible().status).toBe(503);
  expect(vivo().status).toBe(200);

  const reinicio = asegurarServidor();
  salidaSiguiente.write("PUERTO 3016\n");
  await reinicio;
  expect(disponible().status).toBe(200);
  siguiente.emit("exit", 0, null);
});

it("responde 200 si PLUMA_SERVIDOR no es 1, sin lanzar Python", async () => {
  const arrancar = vi.mocked(spawn);
  arrancar.mockClear();
  for (const valor of ["0", ""]) {
    vi.stubEnv("PLUMA_SERVIDOR", valor);
    const respuesta = disponible();
    expect(respuesta.status).toBe(200);
    await expect(respuesta.json()).resolves.toEqual({ ok: true });
  }
  expect(arrancar).not.toHaveBeenCalled();
});

it("rechaza el arranque si Python sale antes del puerto y el siguiente intento relanza", async () => {
  limpiarMotor();
  vi.spyOn(console, "error").mockImplementation(() => {});
  const hijo = procesoPython();
  const siguiente = procesoPython();
  const arrancar = vi.mocked(spawn).mockReset()
    .mockReturnValueOnce(hijo)
    .mockReturnValueOnce(siguiente);

  let motivo: Error | undefined;
  const arranque = asegurarServidor().then(
    () => undefined,
    (error: Error) => {
      motivo = error;
    },
  );
  hijo.emit("exit", 0, null);
  await arranque;
  expect(motivo?.message).toBe("arranque");
  expect(arrancar).toHaveBeenCalledTimes(1);

  const reinicio = asegurarServidor();
  (siguiente.stdout as PassThrough).write("PUERTO 3017\n");
  await expect(reinicio).resolves.toBe("http://127.0.0.1:3017");
  expect(arrancar).toHaveBeenCalledTimes(2);
  siguiente.emit("exit", 0, null);
});

it("rechaza el arranque si Python recibe una señal antes del puerto", async () => {
  limpiarMotor();
  vi.spyOn(console, "error").mockImplementation(() => {});
  const hijo = procesoPython();
  vi.mocked(spawn).mockReset().mockReturnValueOnce(hijo);

  let motivo: Error | undefined;
  const arranque = asegurarServidor().then(
    () => undefined,
    (error: Error) => {
      motivo = error;
    },
  );
  hijo.emit("exit", null, "SIGKILL");
  await arranque;
  expect(motivo?.message).toBe("arranque");
});
