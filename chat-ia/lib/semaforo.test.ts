import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { crearSemaforo, cupoDe } from "./semaforo";

let n = 0;
const nuevo = (maximo: number, porUsuario?: number) => crearSemaforo(`prueba-${n += 1}`, () => maximo, porUsuario);

describe("semáforo con cola", () => {
  beforeEach(() => vi.stubEnv("PLUMA_ESPERA_CUPO_MS", "1000"));
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it("atiende la cola en orden, dice el puesto y no deja que otro se adelante", async () => {
    const s = nuevo(1);
    const [a, b, c] = [s.pedir()!, s.pedir()!, s.pedir()!];
    expect([a, b, c].map((t) => t.delante())).toEqual([null, 0, 1]);
    a.soltar();
    expect(await b.entrada).toBe(true);
    const tarde = s.pedir()!;
    expect([b, c, tarde].map((t) => t.delante())).toEqual([null, 0, 1]);
    for (const turno of [tarde, c, b]) turno.soltar();
    expect(s.enCurso()).toBe(0);
  });

  it("soltar dos veces libera un solo lugar", async () => {
    const s = nuevo(2);
    const [a, b] = [s.pedir()!, s.pedir()!];
    a.soltar();
    a.soltar();
    expect(s.enCurso()).toBe(1);
    b.soltar();
    expect(s.enCurso()).toBe(0);
  });

  it("al vencer la espera no entra y no pierde el lugar de nadie", async () => {
    vi.useFakeTimers();
    const s = nuevo(1, 1);
    const a = s.pedir("a")!;
    const b = s.pedir("b")!;
    await vi.advanceTimersByTimeAsync(1000);
    expect(await b.entrada).toBe(false);
    b.soltar();
    a.soltar();
    expect([s.enCurso(), s.enCola()]).toEqual([0, 0]);
    expect(s.pedir("b")!.delante()).toBeNull();
  });

  it("si el alumno se va, sale de la cola y entra el siguiente", async () => {
    const s = nuevo(1, 1);
    const a = s.pedir("a")!;
    const control = new AbortController();
    const seVa = s.pedir("b", control.signal)!;
    const sigue = s.pedir("c")!;
    control.abort();
    expect(await seVa.entrada).toBe(false);
    expect(sigue.delante()).toBe(0);
    a.soltar();
    expect(await sigue.entrada).toBe(true);
    // Ya se había ido al pedir: no ocupa nada.
    expect(await s.pedir("b", AbortSignal.abort())!.entrada).toBe(false);
    expect([s.enCurso(), s.enCola()]).toEqual([1, 0]);
  });

  it("cancelar un pedido que ya entró no libera su lugar: lo suelta quien lo atiende", () => {
    const s = nuevo(1);
    const control = new AbortController();
    const a = s.pedir("a", control.signal)!;
    control.abort();
    expect(s.enCurso()).toBe(1);
    a.soltar();
    expect(s.enCurso()).toBe(0);
  });

  it("dos copias con el mismo nombre comparten el tope", () => {
    const [a, b] = [crearSemaforo("compartido", () => 1), crearSemaforo("compartido", () => 1)];
    const primero = a.pedir()!;
    const segundo = b.pedir()!;
    expect(segundo.delante()).toBe(0);
    primero.soltar();
    expect(segundo.delante()).toBeNull();
    segundo.soltar();
  });

  it("el cupo sale de la variable y, si no es válida, del valor por defecto", () => {
    for (const malo of ["", "x", "-1", "0", "1.5"]) {
      vi.stubEnv("PLUMA_CUPO_CHAT", malo);
      expect(cupoDe("PLUMA_CUPO_CHAT")).toBe(40);
    }
    vi.stubEnv("PLUMA_CUPO_CHAT", "12");
    expect(cupoDe("PLUMA_CUPO_CHAT")).toBe(12);
  });
});
