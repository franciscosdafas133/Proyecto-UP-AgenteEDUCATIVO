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
});

describe("ejecutarPython", () => {
  it("mata el proceso que duerme más que el plazo", async () => {
    const dir = mkdtempSync(path.join(tmpdir(), "pluma-"));
    const script = path.join(dir, "dormir.py");
    writeFileSync(script, "import time\ntime.sleep(30)\n");
    process.env.PLUMA_PLAZO_MS = "400";
    const inicio = Date.now();
    const salida = await ejecutarPython(script, "", new AbortController().signal);
    expect(Date.now() - inicio).toBeLessThan(5000);
    expect(salida.code).not.toBe(0);
  });
});
