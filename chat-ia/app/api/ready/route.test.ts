import { ChildProcess, spawn } from "node:child_process";
import { PassThrough } from "node:stream";
import { afterEach, expect, it, vi } from "vitest";
import { asegurarServidor } from "@/lib/pluma-servicio";
import { GET as vivo } from "../health/route";
import { GET as disponible } from "./route";

vi.mock("node:child_process", { spy: true });

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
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
