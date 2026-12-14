// @vitest-environment jsdom

import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PEDIR_CONSULTA_FOTO } from "@/lib/consulta-foto";
import Composer from "./Composer";
import FotoManuscrita from "./FotoManuscrita";
import MessageBubble from "./MessageBubble";

vi.mock("@/lib/preparar-foto", () => ({
  TIPOS_FOTO: "image/jpeg", prepararFoto: async (archivo: File) => archivo,
}));

let contenedor: HTMLDivElement;
let raiz: Root;
let imagen: File;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  imagen = new File(["foto"], "parrafo.jpg", { type: "image/jpeg" });
});

afterEach(() => {
  act(() => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function adjuntar(archivo: File = imagen) {
  const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
  Object.defineProperty(input, "files", { value: [archivo], configurable: true });
  await act(async () => { input.dispatchEvent(new Event("change", { bubbles: true })); });
}

function escribir(campo: HTMLInputElement | HTMLTextAreaElement, texto: string) {
  act(() => {
    const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(campo), "value")!.set!;
    setter.call(campo, texto);
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function boton(nombre: string) {
  return Array.from(contenedor.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") ?? b.textContent?.trim()) === nombre)!;
}

describe("Adjunto integrado en el Composer", () => {
  it("muestra miniatura para imágenes, revoca objectURL al quitar y acepta cualquier tipo de archivo", async () => {
    const createUrl = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview-1");
    const revokeUrl = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    const onSend = vi.fn();

    act(() => raiz.render(createElement(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));
    const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
    // Sin filtro restrictivo accept: permite fotos, PDFs, DOCX, TXT, MD, CSV, etc.
    expect(input.getAttribute("accept")).toBeNull();

    await adjuntar(imagen);
    expect(createUrl).toHaveBeenCalledWith(imagen);
    expect(contenedor.querySelector('img[src="blob:preview-1"]')).toBeTruthy();
    expect(contenedor.textContent).toContain("parrafo.jpg");
    expect(onSend).not.toHaveBeenCalled();

    act(() => boton("Quitar adjunto").click());
    expect(revokeUrl).toHaveBeenCalledWith("blob:preview-1");
    expect(contenedor.textContent).not.toContain("parrafo.jpg");
  });

  it("permite enviar un archivo sin escribir texto y también con texto junto", async () => {
    const onSend = vi.fn();
    act(() => raiz.render(createElement(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));

    const pdf = new File(["%PDF-1.4"], "ensayo.pdf", { type: "application/pdf" });
    await adjuntar(pdf);
    expect(contenedor.textContent).toContain("ensayo.pdf");
    expect(contenedor.textContent).toContain("PDF");

    await act(async () => { boton("Enviar").click(); });
    expect(contenedor.querySelector('[role="alert"]')).toBeNull();
    expect(onSend).toHaveBeenCalledWith("", pdf);
    expect(contenedor.textContent).not.toContain("ensayo.pdf");

    const docx = new File(["PK\x03\x04"], "tarea.docx", {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
    await adjuntar(docx);
    const campo = contenedor.querySelector("textarea")!;
    escribir(campo, " ¿Mi párrafo es analizante? ");
    await act(async () => { boton("Enviar").click(); });
    expect(onSend).toHaveBeenLastCalledWith("¿Mi párrafo es analizante?", docx);
    expect(contenedor.textContent).not.toContain("tarea.docx");
  });

  it("valida archivos vacíos o demasiado grandes con alerta clara", async () => {
    const onSend = vi.fn();
    act(() => raiz.render(createElement(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));

    const vacio = new File([], "vacio.txt", { type: "text/plain" });
    await adjuntar(vacio);
    expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain("vacío");
    expect(contenedor.textContent).not.toContain("vacio.txt");

    const docAntiguo = new File(["datos"], "viejo.doc", { type: "application/msword" });
    await adjuntar(docAntiguo);
    expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain(".docx");
  });

  it("conserva el mensaje y muestra alerta si la preparación del archivo falla", async () => {
    const onSend = vi.fn().mockResolvedValue("No se puede leer este formato de archivo.");
    act(() => raiz.render(createElement(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));

    const raro = new File(["bin"], "archivo.bin", { type: "application/octet-stream" });
    await adjuntar(raro);
    const campo = contenedor.querySelector("textarea")!;
    escribir(campo, "Revisa esto");
    await act(async () => { boton("Enviar").click(); });

    expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain("No se puede leer este formato");
    expect(campo.value).toBe("Revisa esto");
    expect(contenedor.textContent).toContain("archivo.bin");
  });

  it("permite pegar una imagen desde el portapapeles y arrastrar un archivo", async () => {
    const onSend = vi.fn();
    act(() => raiz.render(createElement(Composer, { onSend, onStop: vi.fn(), isStreaming: false, visible: true })));

    const campo = contenedor.querySelector("textarea")!;
    const captura = new File(["png"], "captura.png", { type: "image/png" });
    const eventoPegar = new Event("paste", { bubbles: true, cancelable: true }) as unknown as ClipboardEvent;
    Object.defineProperty(eventoPegar, "clipboardData", {
      value: {
        getData: () => "",
        items: [{ kind: "file", getAsFile: () => captura }],
        files: [captura],
      },
    });
    await act(async () => { campo.dispatchEvent(eventoPegar); });
    expect(contenedor.textContent).toContain("captura.png");

    const zona = contenedor.querySelector(".pluma-composer")!;
    const nota = new File(["hola mundo"], "apuntes.md", { type: "text/markdown" });
    const eventoSoltar = new Event("drop", { bubbles: true, cancelable: true }) as unknown as DragEvent;
    Object.defineProperty(eventoSoltar, "dataTransfer", {
      value: { files: [nota], types: ["Files"] },
    });
    await act(async () => { zona.dispatchEvent(eventoSoltar); });
    expect(contenedor.textContent).toContain("apuntes.md");
  });

  it("deshabilita envío mientras preparando está activo", async () => {
    const onSend = vi.fn();
    act(() => raiz.render(createElement(Composer, {
      onSend, onStop: vi.fn(), isStreaming: false, visible: true, preparando: true,
    })));
    expect(boton("Enviar").disabled).toBe(true);
    expect(boton("Adjuntar archivo").disabled).toBe(true);
  });
});

describe("MessageBubble con adjunto", () => {
  it("renderiza miniatura para imagen en sesión y pastilla para documentos persistidos", () => {
    act(() => raiz.render(createElement(MessageBubble, {
      message: {
        id: "m1",
        role: "user",
        content: "Corrige las tildes",
        createdAt: 1,
        adjunto: { nombre: "cuaderno.jpg", tipo: "imagen", tamano: 2048, previewUrl: "blob:img-1" },
      },
    })));
    expect(contenedor.querySelector('img[src="blob:img-1"]')).toBeTruthy();
    expect(contenedor.textContent).toContain("cuaderno.jpg");
    expect(contenedor.textContent).toContain("Corrige las tildes");

    act(() => raiz.render(createElement(MessageBubble, {
      message: {
        id: "m2",
        role: "user",
        content: "Explícame el ejercicio 2",
        createdAt: 2,
        adjunto: { nombre: "practica.pdf", tipo: "pdf", tamano: 15_360 },
      },
    })));
    expect(contenedor.querySelector("img")).toBeNull();
    expect(contenedor.textContent).toContain("practica.pdf");
    expect(contenedor.textContent).toContain("15 KB");
    expect(contenedor.textContent).toContain("Explícame el ejercicio 2");
  });
});

describe("Confirmación de la foto (QuizPractico)", () => {
  it("pide la consulta si se abrió la tarjeta sin adjunto inicial", async () => {
    const fetchFoto = vi.fn().mockResolvedValueOnce(Response.json({ legible: true, id: "f", token: "t", texto: "Un párrafo." }))
      .mockResolvedValueOnce(Response.json({ comentario: "Revisión.", solucion: "", errores: [] }));
    vi.stubGlobal("fetch", fetchFoto);
    act(() => raiz.render(createElement(FotoManuscrita)));
    await adjuntar();
    act(() => boton("Sí, es lo que escribí").click());
    const campo = contenedor.querySelector<HTMLInputElement>('input[type="text"]')!;
    expect(campo.required).toBe(true);
    expect(document.activeElement).toBe(campo);
    expect(contenedor.querySelector('[role="alert"]')?.textContent).toBe(PEDIR_CONSULTA_FOTO);
    expect(fetchFoto).toHaveBeenCalledTimes(1);

    escribir(campo, "¿Está bien escrito?");
    await act(async () => { boton("Sí, es lo que escribí").click(); });
    expect(JSON.parse(fetchFoto.mock.calls[1][1].body)).toMatchObject({ destino: "revision", consulta: "¿Está bien escrito?" });
  });

  it.each([false, true])("ofrece subir una porción y bloquea confirmar cuando el OCR está incompleto (quiz=%s)", async (quiz) => {
    const fetchFoto = vi.fn().mockResolvedValue(Response.json({ incompleta: true }));
    vi.stubGlobal("fetch", fetchFoto);
    const usarTexto = vi.fn();
    act(() => raiz.render(createElement(FotoManuscrita, { usarTexto: quiz ? usarTexto : undefined })));
    await adjuntar();
    expect(contenedor.querySelector('[role="alert"]')?.textContent).toContain("La transcripción quedó incompleta.");
    expect(boton("Subir una porción de la página")).toBeTruthy();
    expect(boton("Sí, es lo que escribí")).toBeUndefined();
    expect(usarTexto).not.toHaveBeenCalled();
  });
});
