import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { ejecutarPython, soltarCupo, tomarCupo } from "./pluma-proceso";

describe("cupo de procesos", () => {
  it("deja pasar dos y rechaza el tercero", () => {
    expect(tomarCupo()).toBe(true);
    expect(tomarCupo()).toBe(true);
    expect(tomarCupo()).toBe(false);
    soltarCupo();
    soltarCupo();
  });

  it("deja a cada alumno un solo pedido a la vez y conserva el tope global", () => {
    expect(tomarCupo("a")).toBe(true);
    expect(tomarCupo("a")).toBe(false);
    expect(tomarCupo("b")).toBe(true);
    expect(tomarCupo("c")).toBe(false);
    soltarCupo("a");
    expect(tomarCupo("c")).toBe(true);
    expect(tomarCupo("a")).toBe(false);
    soltarCupo("b");
    expect(tomarCupo("a")).toBe(true);
    soltarCupo("a");
    soltarCupo("c");
    expect(tomarCupo("a")).toBe(true);
    soltarCupo("a");
  });
});

describe("ejecutarPython", () => {
  it("mata el proceso que duerme más que el plazo", async () => {
    const dir = mkdtempSync(path.join(tmpdir(), "pluma-"));
    const script = path.join(dir, "dormir.py");
    writeFileSync(script, "import time\ntime.sleep(30)\n");
    process.env.PLUMA_PLAZO_MS = "400";
    const inicio = Date.now();
    const salida = await ejecutarPython(script, "", new AbortController().signal);
    delete process.env.PLUMA_PLAZO_MS;
    expect(Date.now() - inicio).toBeLessThan(5000);
    expect(salida.code).not.toBe(0);
  });

  it("no tumba Node si la señal ya está abortada", async () => {
    const salida = await ejecutarPython("no-importa.py", "x".repeat(1024 * 1024), AbortSignal.abort());
    expect(salida.errorArranque).toBe("abortado");
    expect(salida.code).toBeNull();
  });
});
