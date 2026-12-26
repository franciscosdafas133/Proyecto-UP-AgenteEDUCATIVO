import { describe, expect, it } from "vitest";
import { anonimizarSugerencia, MAX_SUGERENCIA, pedidoSugerencia, tienePreguntaEnQuiz } from "./sugerencias";

const UUID = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f01";

describe("pedidoSugerencia", () => {
  it("acepta un pedido válido por cada pantalla y contexto", () => {
    expect(pedidoSugerencia.safeParse({ pantalla: "chat", texto: "Falta un ejemplo", turnoId: UUID }).success).toBe(true);
    expect(pedidoSugerencia.safeParse({
      pantalla: "quiz", texto: "Clave dudosa", quizId: UUID, preguntaId: "coma-01", tema: "coma",
    }).success).toBe(true);
    expect(pedidoSugerencia.safeParse({ pantalla: "practica", texto: "No entendí la pista", practicaId: UUID, tema: "coma" }).success).toBe(true);
    expect(pedidoSugerencia.safeParse({ pantalla: "repaso", texto: "Quisiera filtrar por tema" }).success).toBe(true);
  });

  it("rechaza texto vacío o de más de 1000 caracteres", () => {
    expect(pedidoSugerencia.safeParse({ pantalla: "chat", texto: "   " }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "chat", texto: "a".repeat(MAX_SUGERENCIA) }).success).toBe(true);
    expect(pedidoSugerencia.safeParse({ pantalla: "chat", texto: "a".repeat(MAX_SUGERENCIA + 1) }).success).toBe(false);
  });

  it("exige quizId cuando viene preguntaId, valida tema contra lib/temas.ts y rechaza pantallas desconocidas", () => {
    expect(pedidoSugerencia.safeParse({ pantalla: "quiz", texto: "Error", preguntaId: "coma-01" }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "docente", texto: "Error" }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "chat", texto: "Error", turnoId: "no-uuid" }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "practica", texto: "Error", tema: "tema-inventado" }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "practica", texto: "Error", tema: "sin-tema" }).success).toBe(false);
    expect(pedidoSugerencia.safeParse({ pantalla: "practica", texto: "Error", tema: "acentuacion" }).success).toBe(true);
  });
});

describe("anonimizarSugerencia", () => {
  it("anonimiza datos personales y mantiene el largo dentro del tope", () => {
    expect(anonimizarSugerencia("Hola, soy Ana y mi correo es ana@alum.up.edu.pe, cel 987654321"))
      .toBe("Hola, soy [nombre] y mi correo es [correo], cel [telefono]");
    const largo = `${"Ana ".repeat(250)}`;
    expect(largo.length).toBe(MAX_SUGERENCIA);
    const anon = anonimizarSugerencia(largo);
    expect(anon).not.toContain("Ana");
    expect(Array.from(anon).length).toBeLessThanOrEqual(MAX_SUGERENCIA);
  });
});

describe("tienePreguntaEnQuiz", () => {
  it("reconoce preguntas presentes en vistas", () => {
    expect(tienePreguntaEnQuiz({ vistas: [{ id: "q1" }] }, "q1")).toBe(true);
    expect(tienePreguntaEnQuiz({ vistas: [{ id: "q1" }] }, "q9")).toBe(false);
    expect(tienePreguntaEnQuiz({ secciones: [{ items: [{ id: "q2" }] }] }, "q2")).toBe(false);
    expect(tienePreguntaEnQuiz(null, "q1")).toBe(false);
  });
});
