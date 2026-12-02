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

  it("rechaza un tabulador que se volvería un sitio ajeno", () => {
    expect(siguienteSeguro("/\t/evil.com")).toBe("/");
    expect(siguienteSeguro("/%09/evil.com")).toBe("/");
  });

  it("rechaza un salto de línea", () => {
    expect(siguienteSeguro("/\n/evil.com")).toBe("/");
  });

  it("rechaza una barra invertida", () => {
    expect(siguienteSeguro("/\\evil.com")).toBe("/");
  });

  it("rechaza %2F%2Fevil.com", () => {
    expect(siguienteSeguro("//evil.com")).toBe("/");
    expect(siguienteSeguro("/%2F%2Fevil.com")).toBe("/");
  });
});
