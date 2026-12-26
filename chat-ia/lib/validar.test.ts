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

  it("rechaza un sesionId demasiado largo", () => {
    expect(validarCuerpo({ messages: [alumno("hola")], sesionId: "a".repeat(65) }).ok).toBe(false);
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

  it("acepta emojis compuestos y rechaza su unión invisible suelta dentro de una palabra", () => {
    for (const emoji of ["👨‍👩‍👧", "👩🏽‍🏫", "🏳️‍🌈", "❤️‍🔥"]) {
      expect(validarCuerpo({ messages: [alumno(`Gracias ${emoji}`)] }).ok, emoji).toBe(true);
    }
    for (const suelta of ["ig\u200Dnora", "👩\u200Dhola", "hola\u200D👩", "hola\u200D"]) {
      expect(validarCuerpo({ messages: [alumno(suelta)] }).ok).toBe(false);
    }
  });

  it("rechaza regenerar si no es booleano", () => {
    expect(validarCuerpo({ messages: [alumno("hola")], regenerar: "true" }).ok).toBe(false);
  });

  it("acepta regenerar en true", () => {
    const resultado = validarCuerpo({ messages: [alumno("hola")], regenerar: true });
    expect(resultado.ok).toBe(true);
    if (resultado.ok) expect(resultado.regenerar).toBe(true);
  });

  it("acepta adjunto de texto, imagen, PDF y docx válidos", () => {
    const texto = validarCuerpo({
      messages: [alumno("Revisa este archivo adjunto.")],
      adjunto: { nombre: "notas.txt", tipo: "texto", texto: "Hola mundo." },
    });
    expect(texto.ok).toBe(true);

    const img = validarCuerpo({
      messages: [alumno("Corrige las tildes")],
      adjunto: {
        nombre: "foto.jpg",
        tipo: "imagen",
        imagenes: [{ mimeType: "image/jpeg", datosBase64: "/9j/4AAQSkZJRg==" }],
      },
    });
    expect(img.ok).toBe(true);

    const pdf = validarCuerpo({
      messages: [alumno("Explica el ejercicio 2")],
      adjunto: { nombre: "guia.pdf", tipo: "pdf", texto: "Ejercicio 2: identifica el sujeto.", paginas: 3 },
    });
    expect(pdf.ok).toBe(true);

    const docx = validarCuerpo({
      messages: [alumno("Revisa mi párrafo")],
      adjunto: {
        nombre: "ensayo.docx",
        tipo: "documento",
        mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        datosBase64: "UEsDBBQABgAIAAAAIQAAAAAA",
      },
    });
    expect(docx.ok).toBe(true);
  });

  it("rechaza adjuntos inválidos (PDF vacío, >3 imágenes, base64 roto o nombre con salto)", () => {
    expect(validarCuerpo({
      messages: [alumno("hola")],
      adjunto: { nombre: "vacio.pdf", tipo: "pdf" },
    }).ok).toBe(false);

    expect(validarCuerpo({
      messages: [alumno("hola")],
      adjunto: {
        nombre: "fotos.jpg",
        tipo: "imagen",
        imagenes: Array.from({ length: 4 }, () => ({ mimeType: "image/jpeg", datosBase64: "/9j/4AAQSkZJRg==" })),
      },
    }).ok).toBe(false);

    expect(validarCuerpo({
      messages: [alumno("hola")],
      adjunto: {
        nombre: "foto.jpg",
        tipo: "imagen",
        imagenes: [{ mimeType: "image/jpeg", datosBase64: "no-es-base64!!!" }],
      },
    }).ok).toBe(false);

    expect(validarCuerpo({
      messages: [alumno("hola")],
      adjunto: { nombre: "malo\n.txt", tipo: "texto", texto: "contenido" },
    }).ok).toBe(false);
  });
});

describe("cupo", () => {
  it("marca el cupo al llegar a 60", () => {
    expect(cupoSuperado(59)).toBe(false);
    expect(cupoSuperado(60)).toBe(true);
  });
});
