import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { apagarDoble, entrada, estado, salud, usarDoble } from "./pruebas/doble";
import { abrirFlujo, asegurarServidor } from "./pluma-servicio";

async function leerTodo(flujo: Awaited<ReturnType<typeof abrirFlujo>>) {
  const texto = await new Response(flujo.cuerpo).text();
  return { texto, fin: await flujo.fin };
}

function esperarSalida(hijo: NonNullable<ReturnType<typeof estado>["hijo"]>) {
  return new Promise<void>((resolve) => {
    if (hijo.exitCode !== null || hijo.signalCode !== null) resolve();
    else hijo.once("exit", () => resolve());
  });
}

describe("proceso compartido (doble en loopback)", () => {
  beforeAll(() => usarDoble());
  afterEach(() => {
    delete process.env.PLUMA_PLAZO_MS;
  });
  afterAll(() => apagarDoble());

  it("abortar antes de las cabeceras no mata el proceso y otra petición termina bien", async () => {
    await asegurarServidor();
    const hijo = estado().hijo;
    const { pid } = await salud();

    const control = new AbortController();
    const cancelada = abrirFlujo(entrada("lento:600"), control.signal);
    const otra = abrirFlujo(entrada("lento:250"), new AbortController().signal);
    setTimeout(() => control.abort(), 50);

    await expect(cancelada).rejects.toThrow();
    const { texto, fin } = await leerTodo(await otra);
    expect(texto).toBe("hola ");
    expect((fin as { texto?: string }).texto).toBe(`hola pid:${pid}`);
    expect(estado().hijo).toBe(hijo);
    expect(hijo?.exitCode).toBeNull();
    expect((await salud()).pid).toBe(pid);
  });

  it("un fallo de OpenAI que anota Python llega a los registros", async () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      await leerTodo(await abrirFlujo(entrada("aviso"), new AbortController().signal));
      await vi.waitFor(() => expect(error).toHaveBeenCalledWith("openai: fallo modelo=doble tipo=limite reintento=si"));
    } finally {
      error.mockRestore();
    }
  });

  it("si vence el plazo y el proceso sigue vivo, no lo reinicia", async () => {
    await asegurarServidor();
    const hijo = estado().hijo;
    process.env.PLUMA_PLAZO_MS = "300";
    await expect(abrirFlujo(entrada("colgar"), new AbortController().signal)).rejects.toThrow();
    expect(estado().hijo).toBe(hijo);
    expect(hijo?.exitCode).toBeNull();
  });

  it("si el proceso cae, la siguiente petición arranca otro", async () => {
    await asegurarServidor();
    const caido = estado().hijo!;
    const { pid } = await salud();
    await expect(abrirFlujo(entrada("morir"), new AbortController().signal)).rejects.toThrow();
    await esperarSalida(caido);
    expect(estado().hijo).not.toBe(caido);

    const { fin } = await leerTodo(await abrirFlujo(entrada("rapido"), new AbortController().signal));
    expect((fin as { texto?: string }).texto).not.toBe(`hola pid:${pid}`);
    expect(estado().hijo).not.toBe(caido);
  });

  it("un fallo tardío del proceso viejo no mata al que ya lo reemplazó", async () => {
    await asegurarServidor();
    const viejo = estado().hijo!;
    const colgada = abrirFlujo(entrada("colgar"), new AbortController().signal);
    // Espera a que la petición quede conectada al proceso viejo.
    for (let i = 0; i < 50 && (await salud()).activos === 0; i += 1) await new Promise((r) => setTimeout(r, 20));
    expect((await salud()).activos).toBe(1);

    // Otro proceso toma el relevo antes de que la petición colgada falle.
    estado().hijo = null;
    estado().base = "";
    await asegurarServidor();
    const nuevo = estado().hijo!;
    expect(nuevo).not.toBe(viejo);

    viejo.kill();
    await expect(colgada).rejects.toThrow();
    expect(estado().hijo).toBe(nuevo);
    expect(nuevo.exitCode).toBeNull();
    expect((await salud()).pid).toBe(nuevo.pid);
  });
});
