// @vitest-environment jsdom

import { createElement as h, act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { conTurno } from "@/lib/cupo";
import { NDJSON_CHAT } from "@/lib/flujo-chat";
import { crearSemaforo, type Turno } from "@/lib/semaforo";
import { TEMAS } from "@/lib/temas";
import Chat from "./Chat";
import Practica from "./Practica";
import QuizPractico from "./QuizPractico";

// El servidor está lleno: la pantalla dice que se espera, avanza con la cola y termina como siempre.
// La cola es la real (lib/semaforo.ts y lib/cupo.ts); solo se simula lo que responde cada ruta.
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));

let cola: ReturnType<typeof crearSemaforo>;
let contenedor: HTMLDivElement;
let raiz: Root;
let senal: AbortSignal | undefined;

const texto = () => contenedor.textContent ?? "";
const montar = (nodo: ReactNode) => act(async () => raiz.render(nodo));
// React dibuja al salir de cada act: se avanza de a poco hasta que se cumpla.
const hasta = (condicion: () => void) => vi.waitFor(async () => {
  await act(async () => { await new Promise((r) => setTimeout(r, 20)); });
  condicion();
}, 4000);

async function clic(etiqueta: string) {
  const boton = [...contenedor.querySelectorAll("button")]
    .find((b) => (b.getAttribute("aria-label") ?? b.textContent?.trim()) === etiqueta);
  expect(boton, etiqueta).toBeDefined();
  await act(async () => boton!.click());
}

function servidor(ruta: string, atender: () => Response) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
    if (url !== ruta || opciones.method !== "POST") return Response.json({ conversaciones: [], intentos: [] });
    senal = opciones.signal ?? undefined;
    const req = new Request(`http://localhost${url}`, { method: "POST", headers: opciones.headers });
    return conTurno(req, cola.pedir()!, async () => atender());
  }));
}

beforeEach(() => {
  cola = crearSemaforo(`pantalla-${crypto.randomUUID()}`, () => 1);
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  Element.prototype.scrollIntoView = vi.fn();
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  localStorage.clear();
  vi.unstubAllGlobals();
  expect([cola.enCurso(), cola.enCola()]).toEqual([0, 0]);
});

function llenar(): Turno[] {
  return [cola.pedir()!, cola.pedir()!];
}

const CHAT = () => new Response(
  '{"tipo":"trozo","texto":"El sujeto es quien realiza la acción."}\n{"tipo":"fin","estado":"ok","persistencia":"guardada"}\n',
  { headers: { "Content-Type": NDJSON_CHAT, "x-turno-id": crypto.randomUUID() } },
);

async function preguntar() {
  await montar(h(Chat, { usuarioId: "prueba" }));
  const caja = contenedor.querySelector<HTMLTextAreaElement>("textarea")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(caja, "¿Qué es el sujeto?");
    caja.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await clic("Enviar");
}

describe("aviso de espera", () => {
  it("el chat dice el puesto, lo actualiza y luego muestra la respuesta", async () => {
    servidor("/api/chat", CHAT);
    const [dentro, delante] = llenar();
    await preguntar();
    await hasta(() => expect(texto()).toContain("Estás en la cola, con 1 delante"));
    dentro.soltar();
    await hasta(() => expect(texto()).toContain("Eres el siguiente de la cola"));
    delante.soltar();
    await hasta(() => expect(texto()).toContain("El sujeto es quien realiza la acción."));
    expect(texto()).not.toContain("la cola");
  });

  it("detener mientras espera quita el aviso", async () => {
    // El navegador corta la lectura al abortar; aquí lo imita el cuerpo de la respuesta.
    vi.stubGlobal("fetch", vi.fn(async (url: string, opciones: RequestInit = {}) => {
      if (url !== "/api/chat") return Response.json({ conversaciones: [] });
      senal = opciones.signal ?? undefined;
      return new Response(new ReadableStream({
        start(controller) {
          controller.enqueue(new TextEncoder().encode('{"tipo":"espera","delante":3}\n'));
          senal!.addEventListener("abort", () => controller.error(new DOMException("Detenido", "AbortError")));
        },
      }), { headers: { "x-espera": "1" } });
    }));
    await preguntar();
    await hasta(() => expect(texto()).toContain("con 3 delante"));
    await clic("Detener");
    await hasta(() => expect(texto()).toContain("Detuviste la respuesta."));
    expect(texto()).not.toContain("delante");
  });

  it("el segundo mensaje del mismo alumno dice que espere la respuesta anterior", async () => {
    const aviso = "Todavía estoy respondiendo tu mensaje anterior. Espera a que termine y vuelve a enviar este.";
    servidor("/api/chat", () => new Response(aviso, { status: 429 }));
    await preguntar();
    await hasta(() => expect(contenedor.querySelector("[role=alert]")?.textContent).toContain(aviso));
  });

  it("la práctica avisa mientras espera y luego se abre", async () => {
    servidor("/api/practica", () => Response.json({ practicaId: "p1", version: 1, vista: {
      fase: "principal", tema: "Sujeto", caso: 1, total: 3, pregunta: "¿Cuál es el sujeto?", nivel: 0, niveles: [1, 2, 3, 4],
      ayuda: null, mensajes: [], ideas: [], acciones: ["responder"],
    } }));
    const turnos = llenar();
    await montar(h(Practica, { tema: TEMAS[0], onSalir: vi.fn(), onOtro: vi.fn(), onQuiz: vi.fn() }));
    await hasta(() => expect(contenedor.querySelector("[role=status]")?.textContent).toContain("con 1 delante"));
    for (const turno of turnos) turno.soltar();
    await hasta(() => expect(texto()).toContain("Tienes una práctica a medias"));
    expect(texto()).not.toContain("la cola");
  });

  it("el quiz avisa mientras espera, sin decir que ya elige ejercicios", async () => {
    servidor("/api/quiz", () => Response.json({ error: "Elige un tema que entre en el quiz." }, { status: 422 }));
    const turnos = llenar();
    await montar(h(QuizPractico, { pedido: "parcial", onSalir: vi.fn() }));
    await clic("Preparar quiz");
    await hasta(() => expect(texto()).toContain("con 1 delante"));
    expect(texto()).not.toContain("Eligiendo ejercicios");
    for (const turno of turnos) turno.soltar();
    await hasta(() => expect(contenedor.querySelector("[role=alert]")?.textContent).toContain("Elige un tema"));
    expect(texto()).not.toContain("la cola");
  });
});
