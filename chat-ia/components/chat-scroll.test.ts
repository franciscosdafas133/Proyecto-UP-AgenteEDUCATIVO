// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
}));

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
  vi.restoreAllMocks();
});

function streamNDJSON(eventos: unknown[], headers: Record<string, string> = {}) {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const ev of eventos) controller.enqueue(encoder.encode(`${JSON.stringify(ev)}\n`));
      controller.close();
    },
  });
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "application/x-ndjson; charset=utf-8", ...headers },
  });
}

describe("Scroll y contención del viewport en Chat", () => {
  it("desplaza el contenedor interno directamente sin llamar scrollIntoView ni dejar div vacío final", async () => {
    const scrollIntoView = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoView;

    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/historial") return Response.json({ conversaciones: [] });
      if (url === "/api/chat") {
        return streamNDJSON(
          [
            { tipo: "trozo", texto: "Una oración simple tiene un solo verbo conjugado." },
            { tipo: "fin", estado: "ok", persistencia: "guardada" },
          ],
          {
            "x-sesion-id": "11111111-1111-4111-8111-111111111111",
            "x-turno-id": "22222222-2222-4222-8222-222222222222",
          },
        );
      }
      return Response.json({});
    }));

    await act(async () => raiz.render(h(Chat, { usuarioId: "scroll-1" })));

    const scroller = contenedor.querySelector<HTMLDivElement>(".pluma-chat-scroll")!;
    Object.defineProperty(scroller, "scrollHeight", { configurable: true, value: 1200 });
    Object.defineProperty(scroller, "clientHeight", { configurable: true, value: 500 });

    const caja = contenedor.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, "¿Qué es una oración simple?");
      caja.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const enviar = contenedor.querySelector<HTMLButtonElement>('button[aria-label="Enviar"]')!;
    await act(async () => {
      enviar.click();
    });

    expect(scrollIntoView).not.toHaveBeenCalled();
    expect(scroller.scrollTop).toBe(1200);

    const contenido = contenedor.querySelector(".pluma-chat-content")!;
    const ultimoHijo = contenido.lastElementChild;
    expect(ultimoHijo).not.toBeNull();
    expect(ultimoHijo!.textContent?.trim().length).toBeGreaterThan(0);
  });

  it("no fuerza el scroll al final si el usuario se desplazó hacia arriba", async () => {
    const ahora = Date.now();
    const conv = {
      id: "conv-scroll",
      title: "Conversación larga",
      updatedAt: ahora,
      sesionId: "11111111-1111-4111-8111-111111111111",
      messages: [
        { id: "u1", role: "user", content: "¿Qué es el sujeto?", createdAt: ahora - 2000 },
        { id: "a1", role: "assistant", content: "Es quien realiza la acción.", createdAt: ahora - 1000 },
      ],
    };
    localStorage.setItem("chat-ia:conversations:scroll-2:conv-scroll", JSON.stringify(conv));

    let resolverHistorial!: (res: Response) => void;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      if (String(input) === "/api/historial") {
        return new Promise<Response>((resolver) => { resolverHistorial = resolver; });
      }
      return Promise.resolve(Response.json({}));
    }));

    await act(async () => raiz.render(h(Chat, { usuarioId: "scroll-2" })));

    const scroller = contenedor.querySelector<HTMLDivElement>(".pluma-chat-scroll")!;
    Object.defineProperty(scroller, "scrollHeight", { configurable: true, value: 1400 });
    Object.defineProperty(scroller, "clientHeight", { configurable: true, value: 500 });
    scroller.scrollTop = 120;
    await act(async () => {
      scroller.dispatchEvent(new Event("scroll"));
    });

    await act(async () => resolverHistorial(Response.json({
      conversaciones: [{
        ...conv,
        updatedAt: ahora + 1000,
        messages: [
          ...conv.messages,
          { id: "u2", role: "user", content: "Dame un ejemplo", createdAt: ahora + 1000 },
        ],
      }],
    })));

    expect(scroller.scrollTop).toBe(120);
  });

  it("evita que el enlace de marca #chat desplace ancestros al hacer clic", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ conversaciones: [] })));
    await act(async () => raiz.render(h(Chat, { usuarioId: "scroll-3" })));

    const titulo = document.getElementById("chat-title")!;
    const focusSpy = vi.spyOn(titulo, "focus");
    const marca = contenedor.querySelector<HTMLAnchorElement>("a.pluma-brand")!;
    const evento = new MouseEvent("click", { bubbles: true, cancelable: true });

    await act(async () => {
      marca.dispatchEvent(evento);
    });

    expect(evento.defaultPrevented).toBe(true);
    expect(focusSpy).toHaveBeenCalledWith({ preventScroll: true });
    expect(document.activeElement).toBe(titulo);
  });

  it("mantiene las reglas CSS de bloqueo de viewport, flex min-height y overscroll-behavior-y", () => {
    const css = readFileSync(resolve(__dirname, "pluma.css"), "utf8");

    expect(css).toMatch(/html:has\(\.pluma-shell\),\s*body:has\(\.pluma-shell\)\s*\{[^}]*overflow:\s*hidden;[^}]*overscroll-behavior-y:\s*none;/);
    expect(css).toMatch(/\.pluma-shell\s*\{[^}]*position:\s*fixed;[^}]*inset:\s*0;[^}]*overflow:\s*clip;[^}]*overscroll-behavior-y:\s*none;/);
    expect(css).toMatch(/\.pluma-chat-inner\s*\{[^}]*min-height:\s*0;[^}]*overflow:\s*clip;/);
    expect(css).toMatch(/\.pluma-chat-scroll\s*\{[^}]*min-height:\s*0;[^}]*overflow-y:\s*auto;[^}]*overscroll-behavior-y:\s*none;/);
    expect(css).toMatch(/\.pluma-sidebar nav\s*\{[^}]*min-height:\s*0;[^}]*overscroll-behavior-y:\s*none;/);
  });
});
