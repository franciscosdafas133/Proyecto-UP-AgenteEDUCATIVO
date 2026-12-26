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
let enviados: { solicitudId: string; regenerar: boolean; messages: { content: string }[] }[];
let responder: (señal?: AbortSignal | null) => Response | Promise<Response>;
let historial: () => Response | Promise<Response>;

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

/** La respuesta no llega; al detenerla, falla como fetch. */
const nuncaLlega = (señal?: AbortSignal | null) => new Promise<Response>((_, rechazar) => {
  señal?.addEventListener("abort", () => rechazar(new DOMException("Detenido", "AbortError")));
});
const mensaje = (role: "user" | "assistant", content: string, extra = {}) =>
  ({ id: crypto.randomUUID(), role, content, createdAt: Date.now(), ...extra });

/** Abre la página con esta conversación ya guardada en el navegador. */
async function abrirCon(messages: object[], sesionId: string = crypto.randomUUID()) {
  await act(async () => raiz.unmount());
  localStorage.setItem("chat-ia:conversations:prueba:c1", JSON.stringify({
    id: "c1", title: "Guardada", updatedAt: Date.now(), sesionId, messages,
  }));
  await montar();
}

async function pulsar(nombre: string) {
  const elemento = boton(nombre);
  expect(elemento).toBeDefined();
  await act(async () => elemento!.click());
  await reposar();
}

async function adjuntar(archivo: File) {
  const entrada = contenedor.querySelector<HTMLInputElement>("input[type=file]")!;
  Object.defineProperty(entrada, "files", { value: [archivo], configurable: true });
  await act(async () => { entrada.dispatchEvent(new Event("change", { bubbles: true })); });
}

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
  historial = () => Response.json({ conversaciones: [] });
  vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
    if (url !== "/api/chat") return historial();
    enviados.push(JSON.parse(String(opciones.body)));
    return responder(opciones.signal);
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
    await abrirCon([mensaje("user", "[Adjunto: foto.jpg]\nCorrige las tildes", { turnoId: crypto.randomUUID() })]);
    await reintentar();
    expect(alerta()).toContain("Vuelve a adjuntar el archivo");
    expect(enviados).toEqual([]);
    expect(document.activeElement).not.toBe(document.body);
  });

  it("un fallo inmediato al enviar un archivo en una conversación nueva también se avisa", async () => {
    responder = () => { throw new TypeError("Failed to fetch"); };
    await adjuntar(new File(["Hola"], "notas.txt", { type: "text/plain" }));
    // Sin act, React dibuja a su ritmo, como en el navegador: el fallo llega antes que el dibujo.
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", false);
    caja().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(enviados).toHaveLength(1));
    await new Promise((r) => setTimeout(r, 50));
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    expect(alerta()).toContain("Sin conexión");
  });

  it("regenera una pregunta con archivo que volvió del servidor", async () => {
    responder = buena;
    await abrirCon([
      mensaje("user", "[Adjunto: foto.jpg]\nCorrige las tildes", { turnoId: crypto.randomUUID() }),
      mensaje("assistant", "Falta una tilde"),
    ]);
    await pulsar("Regenerar respuesta");
    expect(enviados.map((e) => e.regenerar)).toEqual([true]);
    expect(contenedor.textContent).toContain("Respuesta completa");
  });
});

describe("cuándo se ofrece «Reintentar»", () => {
  it("espera al historial: la respuesta puede estar guardada en el servidor", async () => {
    let llegar!: (res: Response) => void;
    historial = () => new Promise((resolver) => { llegar = resolver; });
    const sesion = crypto.randomUUID();
    const pregunta = mensaje("user", PREGUNTA, { turnoId: crypto.randomUUID() });
    await abrirCon([pregunta], sesion);
    expect(burbujas()).toEqual([PREGUNTA]);
    expect(boton("Reintentar")).toBeUndefined();

    await act(async () => llegar(Response.json({ conversaciones: [{
      id: sesion, title: "Guardada", updatedAt: Date.now(), sesionId: sesion,
      messages: [pregunta, mensaje("assistant", "Respuesta guardada")],
    }] })));
    await reposar();
    expect(contenedor.textContent).toContain("Respuesta guardada");
    expect(boton("Reintentar")).toBeUndefined();
  });

  it("no sale mientras otra pestaña puede recibir la respuesta, y sí cuando ya no puede llegar", async () => {
    const hace = Date.now() - 3 * 60_000 + 400;
    await abrirCon([mensaje("user", PREGUNTA, { createdAt: hace }), mensaje("assistant", "", { createdAt: hace })]);
    await reposar();
    expect(burbujas()).toEqual([PREGUNTA]);
    expect(boton("Reintentar")).toBeUndefined();

    await act(async () => { await new Promise((r) => setTimeout(r, 500)); });
    responder = buena;
    await reintentar();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(burbujas()).toEqual([PREGUNTA]);
  });

  it("al recargar mientras se espera la respuesta, sale enseguida", async () => {
    responder = nuncaLlega;
    await escribir(PREGUNTA);
    await enter();
    window.dispatchEvent(new Event("pagehide"));
    await act(async () => raiz.unmount());
    await montar();
    await reposar();
    responder = buena;
    await reintentar();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(burbujas()).toEqual([PREGUNTA]);
    expect(enviados[1].solicitudId).toBe(enviados[0].solicitudId);
  });

  it("al recargar con la respuesta a medias, el texto cortado se puede reintentar", async () => {
    responder = () => flujo(new ReadableStream({ start: (control) => control.enqueue(new TextEncoder().encode(TROZO)) }));
    await escribir(PREGUNTA);
    await enter();
    expect(contenedor.textContent).toContain("El sujeto es");
    window.dispatchEvent(new Event("pagehide"));
    await act(async () => raiz.unmount());
    await montar();
    await reposar();
    responder = buena;
    await reintentar();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(contenedor.textContent).not.toContain("El sujeto es");
    expect(burbujas()).toEqual([PREGUNTA]);
  });

  it("si la página vuelve de la memoria del navegador, la respuesta que llega se ve", async () => {
    let llegar!: (res: Response) => void;
    responder = () => new Promise((resolver) => { llegar = resolver; });
    await escribir(PREGUNTA);
    await enter();
    await act(async () => { window.dispatchEvent(Object.assign(new Event("pagehide"), { persisted: true })); });
    await act(async () => llegar(buena()));
    await reposar();
    expect(contenedor.textContent).toContain("Respuesta completa");
    expect(boton("Reintentar")).toBeUndefined();
  });

  it("no sale mientras esta pestaña espera, aunque tarde mucho", async () => {
    responder = nuncaLlega;
    await escribir(PREGUNTA);
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      await act(async () => {
        caja().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
      });
      await act(async () => { await vi.advanceTimersByTimeAsync(4 * 60_000); });
      expect(boton("Detener")).toBeDefined();
      expect(boton("Reintentar")).toBeUndefined();
    } finally {
      vi.useRealTimers();
    }
  });

  it("no sale mientras se prepara un archivo", async () => {
    await abrirCon([mensaje("user", PREGUNTA)]);
    await reposar();
    expect(boton("Reintentar")).toBeDefined();
    const archivo = new File(["Hola"], "notas.txt", { type: "text/plain" });
    const sinFin = () => new Promise<never>(() => {});
    Object.assign(archivo, { text: sinFin, arrayBuffer: sinFin });
    await adjuntar(archivo);
    await enter();
    expect(contenedor.textContent).toContain("Preparando archivo…");
    expect(boton("Reintentar")).toBeUndefined();
  });

  it("el aviso de una conversación no sale en otra", async () => {
    await abrirCon([mensaje("user", "Otra pregunta"), mensaje("assistant", "Otra respuesta")]);
    await pulsar("Nueva conversación");
    responder = nuncaLlega;
    await escribir(PREGUNTA);
    await enter();
    const guardada = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("Guardada"));
    await act(async () => guardada!.click());
    await reposar();
    expect(contenedor.textContent).toContain("Otra respuesta");
    expect(alerta()).toBeUndefined();
    expect(boton("Reintentar")).toBeUndefined();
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
    await adjuntar(new File(["Hola"], "notas.txt", { type: "text/plain" }));
    await escribir("a".repeat(4025));
    // Vacía el anuncio del contador para ver el que hace el rechazo.
    await act(async () => { contenedor.querySelector("[aria-live=polite].sr-only")!.textContent = ""; });
    await enter();
    expect(anuncio()).toBe("Sobran 25 caracteres");
    expect(enviados).toEqual([]);
    expect(caja().value).toHaveLength(4025);
    expect(contenedor.textContent).toContain("notas.txt");
    expect(contenedor.textContent).toContain("Sobran 25 caracteres");
  });

  it("al volver de «Practicar» está lo último que se escribió, no el texto rechazado", async () => {
    await escribir("a".repeat(4001));
    await enter();
    await escribir("Versión corta");
    await pulsar("Practicar");
    expect(contenedor.querySelector("textarea")).toBeNull();
    await pulsar("Volver al chat");
    expect(caja().value).toBe("Versión corta");
  });
});
