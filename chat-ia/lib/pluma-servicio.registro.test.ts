import { PassThrough } from "node:stream";
import { afterEach, expect, it, vi } from "vitest";
import { registrarFallos } from "./pluma-servicio";

afterEach(() => vi.restoreAllMocks());

it("a los registros solo pasan los fallos del proveedor, también si llegan partidos", async () => {
  const error = vi.spyOn(console, "error").mockImplementation(() => {});
  const salida = new PassThrough();
  registrarFallos(salida);
  salida.write("agente: la respuesta no podía salir así: «texto del ejercicio»\nopenai: fallo modelo=gpt-5.6-luna ti");
  salida.write("po=limite reintento=si\nopenai: fallo modelo=x tipo=limite reintento=si texto del alumno\nella dijo openai: fallo modelo=x tipo=limite reintento=si\n");
  salida.end("openai: recuperado modelo=gpt-5.6-luna tipo=sobrecarga reintento=si\n");
  await vi.waitFor(() => expect(error).toHaveBeenCalledTimes(2));
  expect(error.mock.calls).toEqual([
    ["openai: fallo modelo=gpt-5.6-luna tipo=limite reintento=si"],
    ["openai: recuperado modelo=gpt-5.6-luna tipo=sobrecarga reintento=si"],
  ]);
});
