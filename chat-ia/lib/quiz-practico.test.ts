import { describe, expect, it } from "vitest";
import { enlaceQuiz, modoDelPedido, PALABRA_QUIZ, pideFoto, pideQuiz } from "./quiz-practico";

describe("entrada desde el chat", () => {
  it.each([
    "Hazme un quiz de puntuación", "Quiero practicar para mi parcial", "Quiz de adjetivos y adverbios",
    "Prepara un simulacro para mi final", "Quiero un cuestionario de voz pasiva",
    "Quiero practicar para mi práctica calificada 2", "PC1",
    // Con erratas también.
    "quiero hacfer un quizz", "quizz de tildes", "hazme un quis", "dame un kiz de comas",
    "quiero un cuestonario", "quiero hacer un exámen", "hagamos una prueva",
  ])("abre el quiz para %s", (p) => expect(pideQuiz(p)).toBe(true));

  it.each([
    "¿Cómo se escribe quisiera?", "¿Lleva tilde «quizás»?", "Explícame el uso de la coma", "¿Qué es la prueba de la sustitución?",
  ])("no abre el quiz para %s", (p) => expect(pideQuiz(p)).toBe(false));

  it("no confunde «quizás» con «quiz»", () => {
    expect(PALABRA_QUIZ.test("quiero saber si quizás lleva tilde")).toBe(false);
    expect(pideQuiz("quiero saber si quizás lleva tilde")).toBe(false);
  });

  it.each([
    "Quiero revisar una foto de mi párrafo", "¿Puedo cargar un PDF de mi tarea?",
    "Quiero revisar mi ejercicio escrito a mano", "Tengo una foto con mis respuestas",
    "Quiero subir una imagen JPEG de mi texto",
  ])("abre la revisión para %s", (p) => expect(pideFoto(p)).toBe(true));

  it("distingue el examen final de una pregunta sobre signos al final de una oración", () => {
    expect(modoDelPedido("Quiero practicar para mi final")).toBe("final");
    expect(modoDelPedido("Simulacro de parcial")).toBe("parcial");
    expect(modoDelPedido("Quiero un quiz sobre los signos al final de una oración")).toBe("temas");
    expect(pideQuiz("¿Cuándo termina el párrafo?")).toBe(false);
    expect(pideFoto("¿Qué categoría gramatical tiene la palabra foto?")).toBe(false);
  });
});

describe("enlaces al quiz dentro del chat", () => {
  const origen = "https://pluma.example/";
  it("reconoce el enlace que da Pluma y el de un intento guardado", () => {
    expect(enlaceQuiz("/quiz?pedir=voz%20pasiva", origen)).toEqual({ pedido: "voz pasiva" });
    expect(enlaceQuiz("/quiz", origen)).toEqual({ pedido: "" });
    expect(enlaceQuiz("https://pluma.example/quiz/?id=abc", origen)).toEqual({ pedido: "", id: "abc" });
  });
  it("deja pasar los demás enlaces", () => {
    expect(enlaceQuiz("/repaso", origen)).toBeNull();
    expect(enlaceQuiz("https://otro.example/quiz?pedir=coma", origen)).toBeNull();
    expect(enlaceQuiz("https://dle.rae.es/quiz", origen)).toBeNull();
  });
});
