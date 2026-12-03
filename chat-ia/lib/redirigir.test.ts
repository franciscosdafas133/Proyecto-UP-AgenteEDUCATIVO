import { describe, expect, it } from "vitest";
import { redirigir } from "./redirigir";
import { siguienteSeguro } from "./siguiente";

describe("redirigir", () => {
  it("usa una ruta relativa, sin el origen interno del servidor", () => {
    const res = redirigir("/login", 303);
    expect(res.status).toBe(303);
    expect(res.headers.get("location")).toBe("/login");
  });

  it("con siguienteSeguro no puede mandar a otro dominio", () => {
    for (const pedido of ["//malo.com", "https://malo.com", "/\\malo.com","%2F%2Fmalo.com"]) {
      expect(redirigir(siguienteSeguro(pedido)).headers.get("location")).toBe("/");
    }
    expect(redirigir(siguienteSeguro("/docente?vista=panel")).headers.get("location")).toBe("/docente?vista=panel");
  });
});
