// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OCUPADA } from "@/lib/cupo";
import { NDJSON_CHAT } from "@/lib/flujo-chat";
import Chat from "./Chat";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));

const PREGUNTA = "¿Qué es el sujeto de la oración?";
const TOPE = "Llegaste al máximo de mensajes de esta hora";
const TROZO = '{"tipo":"trozo","texto":"El sujeto es"}\n';

let contenedor: HTMLDivElement;
let raiz: Root;
let enviados: { solicitudId: string; messages: { content: string }[] }[];
let responder: () => Response | Promise<Response>;

const flujo = (cuerpo: BodyInit) => new Response(cuerpo, { headers: { "Content-Type": NDJSON_CHAT } });
const buena = () => flujo('{"tipo":"trozo","texto":"Respuesta completa"}\n{"tipo":"fin","estado":"ok","persistencia":"guardada"}\n');
/** El cuerpo llega a medias y la conexión cae. */
const seCae = () => {
  let leido = false;
  return flujo(new ReadableStream({
    pull(control) {
      if (leido) return control.error(new TypeError("network error"));
      leido = true;
      control.enqueue(new TextEncoder().encode(TROZO));
    },
  }));
};
/** Lo que ve fetch cuando el middleware manda el pedido a /login. */
const aLogin = () => Object.defineProperties(new Response("<html>Ingreso</html>"), {
  redirected: { value: true },
  url: { value: "http://localhost/login" },
});

const caja = () => contenedor.querySelector("textarea")!;
const alerta = () => contenedor.querySelector("[role=alert]")?.textContent;
const burbujas = () => [...contenedor.querySelectorAll(".pluma-user-message")].map((b) => b.textContent);
const anuncio = () => contenedor.querySelector("[aria-live=polite].sr-only")?.textContent;
const boton = (nombre: string) => [...contenedor.querySelectorAll("button")]
  .find((b) => (b.getAttribute("aria-label") ?? b.textContent?.trim()) === nombre);
const reposar = () => act(async () => { await new Promise((r) => setTimeout(r, 20)); });

async function montar() {
  raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(Chat, { usuarioId: "prueba" })));
}

async function escribir(texto: string) {
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja(), texto);
    caja().dispatchEvent(new Event("input", { bubbles: true }));
  });
}

async function enter() {
  await act(async () => {
    caja().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  });
  await reposar();
}

async function reintentar() {
  const elemento = boton("Reintentar");
  expect(elemento).toBeDefined();
  elemento!.focus();
  await act(async () => elemento!.click());
  await reposar();
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  enviados = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
    if (url !== "/api/chat") return Response.json({ conversaciones: [] });
    enviados.push(JSON.parse(String(opciones.body)));
    return responder();
  }));
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  await montar();
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe("cada fallo dice qué pasó y conserva el mensaje", () => {
  it.each<[string, () => Response, string]>([
    ["sesión vencida, cortada por el middleware", aLogin, "Tu sesión se cerró. Entra otra vez Reintentar"],
    ["sesión vencida, cortada por la ruta", () => new Response("Entra con tu correo de la universidad", { status: 401 }),
      "Tu sesión se cerró. Entra otra vez Reintentar"],
    ["sin internet", () => { throw new TypeError("Failed to fetch"); }, "Sin conexión: revisa tu internet. Reintentar"],
    ["servidor lleno", () => new Response(OCUPADA, { status: 429 }), "Hay muchos alumnos ahora: intenta en un minuto. Reintentar"],
    ["tope por hora", () => new Response(TOPE, { status: 429 }), "Llegaste al máximo de mensajes de esta hora. Reintentar"],
    ["respuesta cortada por el servidor", () => flujo(`${TROZO}{"tipo":"fin","estado":"cortado"}\n`), "La respuesta se cortó. Reintentar"],
    ["respuesta cortada por la conexión", seCae, "La respuesta se cortó. Reintentar"],
  ])("%s", async (_caso, falla, mensaje) => {
    responder = falla;
    await escribir(PREGUNTA);
    await enter();
    expect(alerta()).toBe(mensaje);
    expect(burbujas()).toEqual([PREGUNTA]);

    responder = buena;
    await reintentar();
    expect(alerta()).toBeUndefined();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(contenedor.textContent).not.toContain("El sujeto es");
    expect(burbujas()).toEqual([PREGUNTA]);
    // Con el mismo id, el servidor reutiliza la pregunta guardada en vez de guardar otra.
    expect(enviados.map((e) => e.solicitudId)).toEqual([enviados[0].solicitudId, enviados[0].solicitudId]);
    expect(document.activeElement).not.toBe(document.body);
  });

  it("el texto del tope es el que manda la ruta", () => {
    expect(readFileSync(resolve(process.cwd(), "app/api/chat/route.ts"), "utf8")).toContain(`"${TOPE}"`);
  });

  it("la sesión se abre en otra pestaña, para no perder la conversación", async () => {
    responder = aLogin;
    await escribir(PREGUNTA);
    await enter();
    const enlace = contenedor.querySelector<HTMLAnchorElement>("[role=alert] a")!;
    expect([enlace.getAttribute("href"), enlace.target]).toEqual(["/login", "_blank"]);
  });

  it.each<[string, () => Response]>([
    ["sin respuesta", () => new Response("", { status: 500 })],
    ["con la respuesta cortada", seCae],
  ])("al volver a abrir la página, el mensaje que quedó %s se puede reintentar", async (_caso, falla) => {
    responder = falla;
    await escribir(PREGUNTA);
    await enter();
    await act(async () => raiz.unmount());
    await montar();
    expect(burbujas()).toEqual([PREGUNTA]);

    responder = buena;
    await reintentar();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(burbujas()).toEqual([PREGUNTA]);
    expect(boton("Reintentar")).toBeUndefined();
  });

  it("no reintenta sin el archivo una pregunta que volvió del servidor", async () => {
    await act(async () => raiz.unmount());
    localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
      id: "c1", title: "Foto", updatedAt: Date.now(), sesionId: crypto.randomUUID(),
      messages: [{ id: "u1", role: "user", content: "[Adjunto: foto.jpg]\nCorrige las tildes", createdAt: Date.now(), turnoId: crypto.randomUUID() }],
    }));
    await montar();
    await reintentar();
    expect(alerta()).toContain("Vuelve a adjuntar el archivo");
    expect(enviados).toEqual([]);
  });
});

describe("límite del mensaje", () => {
  it("el contador aparece desde 3500 y se va al enviar", async () => {
    responder = buena;
    await escribir("a".repeat(3499));
    expect(contenedor.textContent).not.toContain("de 4000");
    await escribir("a".repeat(3500));
    expect(contenedor.textContent).toContain("3500 de 4000 caracteres");
    expect(anuncio()).toBe("3500 de 4000 caracteres");
    // El lector de pantalla no repite el número en cada tecla.
    await escribir("a".repeat(3501));
    expect(contenedor.textContent).toContain("3501 de 4000 caracteres");
    expect(anuncio()).toBe("3500 de 4000 caracteres");
    await enter();
    expect(enviados).toHaveLength(1);
    expect(contenedor.textContent).not.toContain("de 4000");
  });

  it("al borrar lo escrito, el lector de pantalla deja de decir cuánto sobra", async () => {
    await escribir("a".repeat(4002));
    expect(anuncio()).toBe("Sobran 2 caracteres");
    await escribir("");
    expect(anuncio()).toBe("");
  });

  it("pasado el límite no se envía, dice cuánto sobra y deja lo escrito en el cuadro", async () => {
    responder = buena;
    // La familia mide 5: los 4000 justos entran y uno más ya no.
    const justo = "👨‍👩‍👧".repeat(800);
    await escribir(`${justo}ab`);
    expect(contenedor.textContent).toContain("Sobran 2 caracteres");
    await enter();
    expect(enviados).toEqual([]);
    expect(burbujas()).toEqual([]);
    expect(caja().value).toBe(`${justo}ab`);
    expect(document.activeElement).toBe(caja());
    expect(contenedor.textContent).toContain("Sobran 2 caracteres");
    expect(anuncio()).toBe("Sobran 2 caracteres");

    await escribir(justo);
    await enter();
    expect(enviados.map((e) => e.messages[0].content)).toEqual([justo]);
  });

  it("con un archivo adjunto tampoco se envía ni se pierde nada", async () => {
    const entrada = contenedor.querySelector<HTMLInputElement>("input[type=file]")!;
    Object.defineProperty(entrada, "files", { value: [new File(["Hola"], "notas.txt", { type: "text/plain" })] });
    await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
    await escribir("a".repeat(4025));
    await enter();
    expect(enviados).toEqual([]);
    expect(caja().value).toHaveLength(4025);
    expect(contenedor.textContent).toContain("notas.txt");
    expect(contenedor.textContent).toContain("Sobran 25 caracteres");
  });
});
