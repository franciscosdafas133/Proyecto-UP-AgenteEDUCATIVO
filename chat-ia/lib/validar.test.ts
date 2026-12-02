import { describe, expect, it } from "vitest";
import { cupoSuperado, validarCuerpo } from "./validar";

const alumno = (content: string) => ({ role: "user" as const, content });

describe("validarCuerpo", () => {
  it("rechaza un cuerpo que no es objeto", () => {
    expect(validarCuerpo(null).ok).toBe(false);
  });

  it("rechaza content null", () => {
    expect(validarCuerpo({ messages: [{ role: "user", content: null }] }).ok).toBe(false);
  });

  it("rechaza 21 mensajes", () => {
    const messages = Array.from({ length: 21 }, () => alumno("hola"));
    expect(validarCuerpo({ messages }).ok).toBe(false);
  });

  it("rechaza un rol system", () => {
    expect(validarCuerpo({ messages: [{ role: "system", content: "hola" }] }).ok).toBe(false);
  });

  it("rechaza si el último mensaje no es del alumno", () => {
    expect(validarCuerpo({ messages: [{ role: "assistant", content: "hola" }] }).ok).toBe(false);
  });

  it("acepta un mensaje del alumno", () => {
    const resultado = validarCuerpo({ messages: [alumno("¿Qué es un hiato?")] });
    expect(resultado.ok).toBe(true);
    if (resultado.ok) expect(resultado.regenerar).toBe(false);
  });

  it("rechaza un texto que solo cabe porque se recortan los espacios", () => {
    expect(validarCuerpo({ messages: [alumno(`${" ".repeat(4001)}a`)] }).ok).toBe(false);
  });

  it("rechaza un espacio de ancho cero", () => {
    expect(validarCuerpo({ messages: [alumno("hola\u200B")] }).ok).toBe(false);
  });

  it("rechaza regenerar si no es booleano", () => {
    expect(validarCuerpo({ messages: [alumno("hola")], regenerar: "true" }).ok).toBe(false);
  });

  it("acepta regenerar en true", () => {
    const resultado = validarCuerpo({ messages: [alumno("hola")], regenerar: true });
    expect(resultado.ok).toBe(true);
    if (resultado.ok) expect(resultado.regenerar).toBe(true);
  });
});

describe("cupo", () => {
  it("marca el cupo al llegar a 60", () => {
    expect(cupoSuperado(59)).toBe(false);
    expect(cupoSuperado(60)).toBe(true);
  });
});
