import { describe, expect, it } from "vitest";
import { siguienteSeguro } from "./siguiente";

describe("siguienteSeguro", () => {
  it("deja pasar una ruta interna", () => {
    expect(siguienteSeguro("/login")).toBe("/login");
  });

  it("rechaza //evil.com", () => {
    expect(siguienteSeguro("//evil.com")).toBe("/");
  });

  it("rechaza https://evil.com", () => {
    expect(siguienteSeguro("https://evil.com")).toBe("/");
  });

  it("acepta /docente porque es del mismo sitio", () => {
    expect(siguienteSeguro("/docente")).toBe("/docente");
  });
});
