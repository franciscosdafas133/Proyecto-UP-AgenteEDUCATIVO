import { describe, expect, it } from "vitest";
import { REEMPLAZO, trasReemplazo } from "@/lib/reemplazo";

describe("trasReemplazo", () => {
  it("sin separador deja el texto igual", () => {
    expect(trasReemplazo("Hola")).toBe("Hola");
  });

  it("borra lo mostrado antes del separador", () => {
    const pantalla = "«estadísticas» lleva tilde en la" + REEMPLAZO + "Ese tema no está en el material del curso.";
    expect(trasReemplazo(pantalla)).toBe("Ese tema no está en el material del curso.");
  });

  it("los trozos que siguen al reemplazo se suman", () => {
    const pantalla = trasReemplazo("a medias" + REEMPLAZO + "Completo") + "\n\nFuente: ninguna.";
    expect(trasReemplazo(pantalla)).toBe("Completo\n\nFuente: ninguna.");
  });
});
