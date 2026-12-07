// @vitest-environment jsdom

import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PEDIR_CONSULTA_FOTO } from "@/lib/consulta-foto";
import Composer from "./Composer";
import FotoManuscrita from "./FotoManuscrita";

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
});

async function adjuntar() {
  const input = contenedor.querySelector<HTMLInputElement>('input[type="file"]')!;
  Object.defineProperty(input, "files", { value: [imagen] });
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

describe("Adjunto en el chat", () => {
  it("conserva el adjunto sin enviar, pide la consulta con foco y envía los dos juntos", async () => {
    const onSend = vi.fn();
    const onAdjuntar = vi.fn();
    act(() => raiz.render(createElement(Composer, { onSend, onAdjuntar, onStop: vi.fn(), isStreaming: false, visible: true })));
    await adjuntar();
    expect(contenedor.textContent).toContain("parrafo.jpg");
    expect(onAdjuntar).not.toHaveBeenCalled();
    expect(boton("Quitar adjunto")).toBeTruthy();

    const campo = contenedor.querySelector("textarea")!;
    act(() => boton("Enviar").click());
    const aviso = contenedor.querySelector('[role="alert"]');
    expect(aviso?.textContent).toBe(PEDIR_CONSULTA_FOTO);
    expect(campo.getAttribute("aria-describedby")).toBe(aviso?.id);
    expect(document.activeElement).toBe(campo);
    expect(onSend).not.toHaveBeenCalled();
    expect(onAdjuntar).not.toHaveBeenCalled();

    escribir(campo, " ¿Mi párrafo es analizante? ");
    act(() => boton("Enviar").click());
    expect(onAdjuntar).toHaveBeenCalledExactlyOnceWith(imagen, "¿Mi párrafo es analizante?");
    expect(contenedor.textContent).not.toContain("parrafo.jpg");
  });
});

describe("Confirmación de la foto", () => {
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
