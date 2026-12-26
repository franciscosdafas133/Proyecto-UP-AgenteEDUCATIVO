import { beforeEach, describe, expect, it, vi } from "vitest";
import { hoy } from "./calendario";
import { GALLETA_FECHA } from "./probador";

let galletas: Record<string, string> = {};
let sinAmbito = false;

vi.mock("next/headers", () => ({
  cookies: async () => {
    if (sinAmbito) throw new Error("cookies outside request scope");
    return { get: (n: string) => (n in galletas ? { name: n, value: galletas[n] } : undefined) };
  },
}));

import { fechaDelTurno, leerFechaPrueba, turnoPrueba } from "./fecha-prueba";

beforeEach(() => {
  galletas = {};
  sinAmbito = false;
});

describe("fechaDelTurno", () => {
  it("usa la cookie solo si la cuenta es de demostración y la fecha está entre el 4/1 y el 18/2", async () => {
    galletas[GALLETA_FECHA] = "2027-01-12";
    expect(await fechaDelTurno({ es_demo: true })).toBe("2027-01-12");
    expect(await turnoPrueba({ es_demo: true })).toEqual({ cuenta_prueba: true, fecha_prueba: "2027-01-12" });
  });

  it("una cuenta real siempre ve hoy(), aunque copie la cookie de fecha de prueba", async () => {
    galletas[GALLETA_FECHA] = "2027-01-12";
    const actual = hoy();
    for (const perfil of [{ es_demo: false }, { es_demo: null }, {}, null, undefined]) {
      expect(await fechaDelTurno(perfil)).toBe(actual);
      expect(await turnoPrueba(perfil)).toEqual({ cuenta_prueba: false });
    }
  });

  it("sin cookie, con fecha inválida o fuera de rango vuelve a hoy()", async () => {
    const actual = hoy();
    expect(await fechaDelTurno({ es_demo: true })).toBe(actual);
    expect(await turnoPrueba({ es_demo: true })).toEqual({ cuenta_prueba: true });
    for (const mala of ["", "2027-01-03", "2027-02-19", "2027-01-32", "12/1/2027", "2027-01-12T00:00:00Z"]) {
      galletas[GALLETA_FECHA] = mala;
      expect(await leerFechaPrueba(), mala).toBeNull();
      expect(await fechaDelTurno({ es_demo: true }), mala).toBe(actual);
      expect(await turnoPrueba({ es_demo: true }), mala).toEqual({ cuenta_prueba: true });
    }
  });

  it("fuera de un pedido Next cae seguro a hoy() sin lanzar error", async () => {
    sinAmbito = true;
    expect(await leerFechaPrueba()).toBeNull();
    expect(await fechaDelTurno({ es_demo: true })).toBe(hoy());
    expect(await turnoPrueba({ es_demo: true })).toEqual({ cuenta_prueba: true });
  });
});
