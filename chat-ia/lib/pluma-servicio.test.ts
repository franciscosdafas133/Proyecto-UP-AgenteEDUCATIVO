import { describe, expect, it } from "vitest";
import { leerEvento } from "./pluma-servicio";

describe("flujo NDJSON", () => {
  it("lee un trozo y el cierre", () => {
    expect(leerEvento('{"tipo":"trozo","texto":"hola"}')).toEqual({ tipo: "trozo", texto: "hola" });
    const fin = leerEvento('{"tipo":"fin","texto":"hola","pasajes":[]}');
    expect(fin?.tipo).toBe("fin");
  });

  it("ignora una línea vacía", () => {
    expect(leerEvento("  ")).toBeNull();
  });
});
