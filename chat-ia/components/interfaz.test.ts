// @vitest-environment jsdom

import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import Chat from "./Chat";
import MessageBubble from "./MessageBubble";

vi.mock("next/navigation", () => ({ useRouter: () => ({}) }));

let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

function boton(etiqueta: string) {
  const elemento = [...contenedor.querySelectorAll<HTMLButtonElement>("button")]
    .find((b) => (b.getAttribute("aria-label") ?? b.textContent?.trim()) === etiqueta);
  expect(elemento).toBeDefined();
  return elemento!;
}

function clic(etiqueta: string) {
  return act(async () => {
    const elemento = boton(etiqueta);
    elemento.focus();
    elemento.click();
  });
}

function tituloRegion(texto: string) {
  const region = contenedor.querySelector("#chat")!;
  const id = region.getAttribute("aria-labelledby");
  const titulo = document.getElementById(id ?? "");
  expect(titulo?.textContent).toBe(texto);
  expect(region.contains(titulo)).toBe(true);
  expect(titulo?.getAttribute("tabindex")).toBe("-1");
  expect(document.activeElement).toBe(titulo);
}

describe("Foco del chat", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ intentos: [] })));
  });

  it("enfoca el encabezado que da nombre a la región al abrir el quiz y al volver", async () => {
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    expect(document.activeElement).toBe(document.body);
    await clic("Quiz");
    tituloRegion("Quiz práctico");
    await clic("Volver al chat");
    tituloRegion("Nueva conversación");
  });

  it("enfoca el selector y el encabezado de la práctica mientras carga", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    await clic("Practicar");
    tituloRegion("¿Qué tema quieres practicar?");
    const tema = contenedor.querySelector<HTMLButtonElement>(".practica-temas button")!;
    await clic(tema.textContent!.trim());
    tituloRegion("Preparando tu práctica…");
    await clic("Volver al chat");
    tituloRegion("Nueva conversación");
  });

  it("cierra el diálogo al pasar a escritorio y enfoca un botón visible del historial", async () => {
    const escritorio = Object.assign(new EventTarget(), { matches: false });
    vi.stubGlobal("matchMedia", vi.fn(() => escritorio));
    await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
    await clic("Abrir historial");
    expect(document.activeElement).toBe(boton("Cerrar historial"));
    expect(contenedor.querySelector("[role=dialog]")).not.toBeNull();
    await act(async () => {
      escritorio.matches = true;
      escritorio.dispatchEvent(new Event("change"));
    });
    expect(contenedor.querySelector("[role=dialog]")).toBeNull();
    expect(document.activeElement).toBe(boton("Nueva conversación"));
  });
});

describe("Reenvío de la confirmación", () => {
  beforeEach(async () => {
    vi.stubEnv("NEXT_PUBLIC_CONFIRMAR_CORREO", "1");
    await act(async () => raiz.render(h(LoginPage)));
    const correo = contenedor.querySelector<HTMLInputElement>("#correo")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(correo, "prueba@alum.up.edu.pe");
      correo.dispatchEvent(new Event("input", { bubbles: true }));
    });
  });

  it("reenvía con solo el correo y devuelve un aviso genérico", async () => {
    const enviar = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", enviar);
    expect(contenedor.querySelector<HTMLInputElement>("#clave")!.value).toBe("");
    await clic("Reenviar confirmación");
    expect(enviar).toHaveBeenCalledOnce();
    expect(enviar).toHaveBeenCalledWith("/api/auth/reenviar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "prueba@alum.up.edu.pe" }),
    });
    expect(contenedor.querySelector("[role=status]")?.textContent)
      .toBe("Si la cuenta existe, reenviamos el correo de confirmación.");
  });

  it("distingue el 409 del 500 y maneja el fallo de red sin exponer el cuerpo del proveedor", async () => {
    const enviar = vi.fn()
      .mockResolvedValueOnce(new Response("Detalle privado", { status: 409 }))
      .mockResolvedValueOnce(new Response("Detalle privado", { status: 500 }))
      .mockRejectedValueOnce(new Error("Sin red"));
    vi.stubGlobal("fetch", enviar);
    await clic("Reenviar confirmación");
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe("La confirmación de correo no está activa.");
    await clic("Reenviar confirmación");
    const temporal = "No se pudo reenviar la confirmación. Intenta de nuevo en unos minutos.";
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe(temporal);
    await clic("Reenviar confirmación");
    expect(contenedor.querySelector("[role=status]")?.textContent).toBe(temporal);
    expect(boton("Reenviar confirmación").disabled).toBe(false);
  });
});

it("muestra 👍/👎 sin pasar el mouse y envía la valoración del turno", async () => {
  const onValorar = vi.fn();
  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0 },
      turnoValorable: "11111111-1111-4111-8111-111111111111",
      onValorar,
    }),
  ));
  const barra = contenedor.querySelector("[data-acciones-respuesta]");
  expect(barra?.className).not.toMatch(/opacity-0/);
  await clic("Me sirvió");
  expect(onValorar).toHaveBeenCalledWith("respuesta", "11111111-1111-4111-8111-111111111111", 1);
  boton("No me sirvió");
});

it("anuncia el rechazo del portapapeles y confirma solo después de escribir", async () => {
  const escribir = vi.fn().mockRejectedValueOnce(new Error("Permiso denegado"));
  let terminar!: () => void;
  escribir.mockReturnValueOnce(new Promise<void>((resolver) => { terminar = resolver; }));
  vi.spyOn(window, "navigator", "get").mockReturnValue(Object.create(navigator, {
    clipboard: { value: { writeText: escribir } },
  }));
  await act(async () => raiz.render(
    h(MessageBubble, {
      message: { id: "respuesta", role: "assistant", content: "Una respuesta de EDÜKA", createdAt: 0 },
    }),
  ));
  const iconoOriginal = boton("Copiar respuesta").innerHTML;
  await clic("Copiar respuesta");
  expect(escribir).toHaveBeenCalledWith("Una respuesta de EDÜKA");
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("No se pudo copiar la respuesta.");
  expect(boton("Copiar respuesta").innerHTML).toBe(iconoOriginal);
  await clic("Copiar respuesta");
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("");
  await act(async () => terminar());
  expect(contenedor.querySelector("[role=status]")?.textContent).toBe("Copiado");
});
