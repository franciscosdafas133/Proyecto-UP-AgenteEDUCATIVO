import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cupoChat, ejecutarPython } from "./pluma-proceso";

describe("cupo del chat", () => {
  afterEach(() => vi.unstubAllEnvs());

  function llenar() {
    const turnos = [];
    for (let i = 0; cupoChat.enCola() === 0; i += 1) turnos.push(cupoChat.pedir(`alumno-${i}`)!);
    const entraron = cupoChat.enCurso();
    for (const turno of turnos.reverse()) turno.soltar();
    expect(cupoChat.enCurso()).toBe(0);
    return entraron;
  }

  it("con el servidor persistente caben 40 y sin él, dos", () => {
    vi.stubEnv("PLUMA_SERVIDOR", "1");
    expect(llenar()).toBe(40);
    vi.stubEnv("PLUMA_CUPO_CHAT", "7");
    expect(llenar()).toBe(7);
    vi.stubEnv("PLUMA_SERVIDOR", "");
    expect(llenar()).toBe(2);
  });

  it("deja a cada alumno un solo chat a la vez, en curso o en la cola", () => {
    vi.stubEnv("PLUMA_SERVIDOR", "");
    const [a, b, c] = ["a", "b", "c"].map((alumno) => cupoChat.pedir(alumno)!);
    expect(cupoChat.enCola()).toBe(1);
    expect(cupoChat.pedir("a")).toBeNull();
    expect(cupoChat.pedir("c")).toBeNull();
    a.soltar();
    expect(cupoChat.enCola()).toBe(0);
    const otra = cupoChat.pedir("a")!;
    expect(otra.delante()).toBe(0);
    for (const turno of [otra, b, c]) turno.soltar();
    expect(cupoChat.enCurso()).toBe(0);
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
