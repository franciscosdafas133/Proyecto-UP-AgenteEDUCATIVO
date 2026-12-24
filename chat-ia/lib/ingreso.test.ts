import { describe, expect, it } from "vitest";
import { avisoDeIngreso, urlCallback } from "./ingreso";

describe("avisoDeIngreso", () => {
  it("pide la cuenta de la universidad cuando el dominio no entra", () => {
    expect(avisoDeIngreso("dominio")).toContain("@alum.up.edu.pe");
  });

  it("no culpa a la cuenta cuando falla el alta", () => {
    const aviso = avisoDeIngreso("alta");
    expect(aviso).toContain("No pudimos crear tu cuenta");
    expect(aviso).not.toMatch(/usa tu cuenta/i);
  });

  it("no detalla el fallo interno del callback", () => {
    expect(avisoDeIngreso("acceso")).toBe("No se pudo completar el ingreso. Intenta de nuevo.");
    expect(avisoDeIngreso("codigo")).toBe("No se pudo completar el ingreso. Intenta de nuevo.");
    expect(avisoDeIngreso(null)).toBe("");
  });
});

describe("urlCallback", () => {
  it("arma la ruta del callback sobre el origen que ve el navegador", () => {
    expect(urlCallback("https://pluma-academica-0ml3.onrender.com")).toBe(
      "https://pluma-academica-0ml3.onrender.com/auth/callback",
    );
    expect(urlCallback("http://localhost:3000/")).toBe("http://localhost:3000/auth/callback");
  });
});
