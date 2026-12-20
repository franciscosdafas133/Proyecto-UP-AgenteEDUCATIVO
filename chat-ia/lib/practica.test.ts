import { describe, expect, it } from "vitest";
import { bancoEnPausa, olvidarPausasBanco, PAUSA_BANCO_MS, pausarBanco, sinClave, validarPractica, type Vista } from "./practica";

const UUID = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f01";

describe("validarPractica", () => {
  it("acepta iniciar con un tema del curso", () => {
    const r = validarPractica({ accion: "iniciar", temaId: "sujeto" });
    expect(r.ok && r.pedido.tema.nombre).toBe("Sujeto");
  });

  it("rechaza temas que no existen, el tema comodín y rutas", () => {
    expect(validarPractica({ accion: "iniciar", temaId: "fotosintesis" }).ok).toBe(false);
    expect(validarPractica({ accion: "iniciar", temaId: "sin-tema" }).ok).toBe(false);
    expect(validarPractica({ accion: "iniciar", temaId: "../sujeto" }).ok).toBe(false);
  });

  it("exige la práctica, la versión y la operación para seguir", () => {
    expect(validarPractica({ accion: "responder", temaId: "sujeto", texto: "x" }).ok).toBe(false);
    expect(validarPractica({ accion: "responder", temaId: "sujeto", texto: "x", practicaId: UUID }).ok).toBe(false);
    expect(validarPractica({
      accion: "responder", temaId: "sujeto", texto: "x", practicaId: UUID, version: 2, operacion: UUID,
    }).ok).toBe(true);
  });

  it("reabre un intento sin crear otro", () => {
    const abierto = validarPractica({ accion: "abrir", temaId: "sujeto" });
    expect(abierto.ok && abierto.pedido.accion).toBe("abrir");
    expect(abierto.ok && abierto.pedido.practicaId).toBeNull();
  });

  it("limita el texto, la opción y los caracteres invisibles", () => {
    const base = { accion: "responder", temaId: "sujeto", practicaId: UUID, version: 2, operacion: UUID };
    expect(validarPractica({ ...base, texto: "a".repeat(1501) }).ok).toBe(false);
    expect(validarPractica({ ...base, texto: "hola​" }).ok).toBe(false);
    expect(validarPractica({ ...base, accion: "opcion", opcion: 3 }).ok).toBe(false);
    expect(validarPractica({ ...base, accion: "borrar" }).ok).toBe(false);
  });
});

describe("sinClave", () => {
  it("no deja pasar la clave aunque el motor la mande por error", () => {
    const vista = {
      fase: "principal",
      tema: "Sujeto",
      caso: 1,
      total: 3,
      pregunta: "¿Cuál es el sujeto?",
      ayuda: { nivel: 2, tipo: "opciones", opciones: ["a", "b", "c"], elegida: null, correcta: 0 },
      mensajes: [],
      ideas: [],
      acciones: ["responder"],
      idea: "Las novelas",
      frase: "El sujeto concuerda",
      partes: [{ texto: "x" }],
      casos: [],
    } as unknown as Vista;
    const limpia = JSON.stringify(sinClave(vista));
    for (const campo of ["\"idea\"", "\"frase\"", "\"partes\"", "\"casos\"", "\"correcta\""]) {
      expect(limpia).not.toContain(campo);
    }
    expect(limpia).toContain("¿Cuál es el sujeto?");
  });
});

describe("pausa del banco fallido", () => {
  it("pausa el tema diez minutos y luego lo libera", () => {
    olvidarPausasBanco();
    expect(bancoEnPausa("coma", 0)).toBe(false);
    pausarBanco("coma", 0);
    expect(bancoEnPausa("coma", PAUSA_BANCO_MS - 1)).toBe(true);
    expect(bancoEnPausa("punto-y-coma", 1)).toBe(false);
    expect(bancoEnPausa("coma", PAUSA_BANCO_MS)).toBe(false);
  });
});
