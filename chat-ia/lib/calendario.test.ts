import { describe, expect, it } from "vitest";
import { hoy, proximaEvaluacion, vistos } from "./calendario";
import calendario from "./calendario-2027-0.json";
import { temaPorId } from "./temas";

const diaSiguiente = (fecha: string) => new Date(Date.parse(fecha) + 86_400_000).toISOString().slice(0, 10);

describe("vistos", () => {
  it("cuenta un tema desde el día siguiente a su clase", () => {
    expect(vistos("2027-01-04")).toEqual([]);
    expect(vistos("2027-01-05")).toEqual([["estructura", "estructura textual"]]);
  });

  it("espera a la última clase del tema", () => {
    const pronombre = ["pronombres", "pronombre"];
    expect(vistos("2027-01-15")).not.toContainEqual(pronombre);
    expect(vistos("2027-01-18")).not.toContainEqual(pronombre);
    expect(vistos("2027-01-19")).toContainEqual(pronombre);
  });

  it("no da por visto un tema entero cuando falta un subtema", () => {
    expect(vistos("2027-02-09").filter(([tema]) => tema === "predicativos")).toEqual([["predicativos", "predicativo subjetivo"]]);
  });

  it("acumula lo visto, día por día, hasta el final del curso", () => {
    let antes: string[] = [];
    for (let ayer = "2026-12-27"; ayer < "2027-02-20"; ayer = diaSiguiente(ayer)) {
      const nuevos = calendario.contenidos.filter((c) => [...c.clases].sort().at(-1) === ayer).map((c) => `${c.tema}/${c.subtema}`);
      const ahora = vistos(diaSiguiente(ayer)).map((par) => par.join("/"));
      expect(new Set(ahora), diaSiguiente(ayer)).toEqual(new Set([...antes, ...nuevos]));
      antes = ahora;
    }
    expect(antes).toHaveLength(calendario.contenidos.length);
  });

  it("rechaza una fecha con hora o mal escrita", () => {
    expect(() => vistos("2027-01-05T23:00:00Z")).toThrow();
    expect(() => vistos("2027-1-5")).toThrow();
  });

  it("solo nombra temas del curso", () => {
    for (const { tema } of calendario.contenidos) expect(temaPorId(tema), tema).toBeDefined();
  });
});

describe("hoy", () => {
  it("da la fecha de Lima aunque en UTC ya sea mañana", () => {
    expect(hoy(new Date("2027-01-05T00:30:00Z"))).toBe("2027-01-04");
    expect(hoy(new Date("2027-01-07T04:59:59Z"))).toBe("2027-01-06");
    expect(hoy(new Date("2027-01-07T05:00:00Z"))).toBe("2027-01-07");
  });

  it("sin argumento usa la hora actual", () => {
    expect(hoy()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});

describe("proximaEvaluacion", () => {
  it("da la que sigue, incluida la de ese mismo día", () => {
    expect(proximaEvaluacion("2026-12-28")).toMatchObject({ id: "practica-1", fecha: "2027-01-13" });
    expect(proximaEvaluacion("2027-01-13")?.id).toBe("practica-1");
    expect(proximaEvaluacion("2027-01-14")?.id).toBe("parcial");
    expect(proximaEvaluacion("2027-02-17")?.id).toBe("final");
    expect(proximaEvaluacion("2027-02-18")).toBeNull();
  });

  it("dice qué entra", () => {
    const entra = proximaEvaluacion("2027-01-04")?.entra;
    expect(entra).toContainEqual(["adverbio", "adverbio"]);
    expect(entra).not.toContainEqual(["pronombres", "pronombre"]);
  });
});
