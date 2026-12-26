// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MAX_SUGERENCIA } from "@/lib/sugerencias";
import { BotonSugerencia } from "./Sugerencia";

const UUID_TURNO = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f01";
const UUID_QUIZ = "7f9c2a8e-1b2c-4d3e-8f4a-5b6c7d8e9f02";

let contenedor: HTMLDivElement;
let raiz: Root;

function escribir(campo: HTMLTextAreaElement, valor: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
  setter.call(campo, valor);
  campo.dispatchEvent(new Event("input", { bubbles: true }));
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

describe("BotonSugerencia", () => {
  it("abre con foco en el campo, atrapa el foco con Tab, cierra con Escape y devuelve el foco al botón", async () => {
    await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat" } })));
    const trigger = contenedor.querySelector<HTMLButtonElement>("button")!;
    await act(async () => trigger.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(dialogo).toBeTruthy();
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    expect(campo.maxLength).toBe(MAX_SUGERENCIA);
    expect(document.activeElement).toBe(campo);

    // Con texto escrito, Enviar queda habilitado y participa en el ciclo de foco.
    await act(async () => escribir(campo, "Un botón no responde"));
    const botones = [...dialogo.querySelectorAll<HTMLElement>("button:not(:disabled), textarea:not(:disabled)")];
    // Tab avanza por código entre todos los elementos enfocables (también desde el medio, para Safari).
    const [cerrarBtn, , cancelarBtn, enviarBtn] = botones;
    expect(botones).toHaveLength(4);
    expect(document.activeElement).toBe(campo);

    for (const esperado of [cancelarBtn, enviarBtn, cerrarBtn, campo]) {
      const ev = new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true });
      await act(async () => { dialogo.dispatchEvent(ev); });
      expect(ev.defaultPrevented).toBe(true);
      expect(document.activeElement).toBe(esperado);
    }

    // Shift+Tab retrocede por código en el orden inverso, sin salir de la caja.
    for (const esperado of [cerrarBtn, enviarBtn, cancelarBtn, campo]) {
      const ev = new KeyboardEvent("keydown", { key: "Tab", shiftKey: true, bubbles: true, cancelable: true });
      await act(async () => { dialogo.dispatchEvent(ev); });
      expect(ev.defaultPrevented).toBe(true);
      expect(document.activeElement).toBe(esperado);
    }

    // Escape cierra y devuelve el foco al botón que abrió la caja.
    await act(async () => {
      dialogo.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    });
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("envía la sugerencia con su contexto, confirma y limpia el borrador", async () => {
    const pedidos: Array<{ url: string; cuerpo: Record<string, unknown> }> = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      pedidos.push({ url, cuerpo: JSON.parse(String(init?.body)) });
      return Response.json({ ok: true });
    }));

    await act(async () => raiz.render(h(BotonSugerencia, {
      contexto: { pantalla: "quiz", quizId: UUID_QUIZ, preguntaId: "coma-01", tema: "coma" },
      etiqueta: "¿Ves un error en esta pregunta?",
      variante: "secundario",
    })));
    await act(async () => contenedor.querySelector("button")!.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "La opción correcta no coincide con el manual."));
    expect(dialogo.textContent).toContain("45 / 1000");

    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    expect(pedidos).toHaveLength(1);
    expect(pedidos[0].url).toBe("/api/sugerencias");
    expect(pedidos[0].cuerpo).toMatchObject({
      pantalla: "quiz",
      quizId: UUID_QUIZ,
      preguntaId: "coma-01",
      tema: "coma",
      texto: "La opción correcta no coincide con el manual.",
    });
    expect(typeof pedidos[0].cuerpo.solicitudId).toBe("string");
    expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
  });

  it("conserva el texto y ofrece reintentar si falla, reutilizando el mismo solicitudId", async () => {
    const cuerpos: Record<string, unknown>[] = [];
    let intento = 0;
    vi.stubGlobal("fetch", vi.fn(async (_: string, init?: RequestInit) => {
      intento += 1;
      cuerpos.push(JSON.parse(String(init?.body)));
      if (intento === 1) return Response.json({ error: "No pude guardar tu sugerencia. Inténtalo otra vez." }, { status: 502 });
      return Response.json({ ok: true });
    }));

    await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat", turnoId: UUID_TURNO } })));
    await act(async () => contenedor.querySelector("button")!.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "El ejemplo tiene una errata"));
    const botonEnviar = dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    botonEnviar.focus();
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    expect(dialogo.querySelector('[role="alert"]')?.textContent).toContain("No pude guardar");
    expect(campo.value).toBe("El ejemplo tiene una errata");
    expect(botonEnviar.textContent).toBe("Reintentar");
    expect(document.activeElement).toBe(botonEnviar);

    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    expect(cuerpos).toHaveLength(2);
    expect(cuerpos[0].solicitudId).toBe(cuerpos[1].solicitudId);
    expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
  });

  it("tras un fallo de red o dos fallos seguidos lleva el aviso a la vista y mantiene el foco en Reintentar", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("sin red"); }));
    const vistos: Array<{ el: Element; arg: unknown }> = [];
    const scrollOriginal = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = function (this: Element, arg?: unknown) {
      vistos.push({ el: this, arg });
    };

    try {
      await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat" } })));
      await act(async () => contenedor.querySelector("button")!.click());

      const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
      const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
      await act(async () => escribir(campo, "Se corta al enviar"));
      const botonEnviar = dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')!;

      for (let i = 0; i < 2; i += 1) {
        // Simula el foco perdido en BODY cuando el botón se desactiva al enviar.
        document.body.focus();
        await act(async () => dialogo.querySelector("form")!.requestSubmit());
        const alerta = dialogo.querySelector('[role="alert"]');
        expect(alerta).not.toBeNull();
        expect(botonEnviar.textContent).toBe("Reintentar");
        expect(document.activeElement).not.toBe(document.body);
        expect(document.activeElement).toBe(botonEnviar);
        expect(vistos.at(-1)).toEqual({ el: alerta, arg: { block: "nearest" } });
      }
      expect(vistos).toHaveLength(2);
    } finally {
      Element.prototype.scrollIntoView = scrollOriginal;
    }
  });

  it("dos toques seguidos no envían dos veces", async () => {
    let resolver!: (r: Response) => void;
    const llamar = vi.fn(() => new Promise<Response>((ok) => { resolver = ok; }));
    vi.stubGlobal("fetch", llamar);

    await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "repaso" } })));
    await act(async () => contenedor.querySelector("button")!.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "Botón lento"));

    const form = dialogo.querySelector("form")!;
    await act(async () => {
      form.requestSubmit();
      form.requestSubmit();
    });
    expect(llamar).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolver(Response.json({ ok: true }));
      await Promise.resolve();
    });
    expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
  });

  it("usa AbortSignal.timeout(15_000) y ofrece Reintentar si vence el plazo", async () => {
    const timeoutSpy = vi.spyOn(AbortSignal, "timeout");
    let intentos = 0;
    vi.stubGlobal("fetch", vi.fn(async (_: string, init?: RequestInit) => {
      intentos += 1;
      expect(init?.signal).toBeInstanceOf(AbortSignal);
      if (intentos === 1) throw new DOMException("tiempo agotado", "TimeoutError");
      return Response.json({ ok: true });
    }));

    try {
      await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat" } })));
      await act(async () => contenedor.querySelector("button")!.click());

      const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
      const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
      await act(async () => escribir(campo, "Respuesta lenta"));
      await act(async () => dialogo.querySelector("form")!.requestSubmit());

      expect(timeoutSpy).toHaveBeenCalledWith(15_000);
      expect(campo.value).toBe("Respuesta lenta");
      expect(dialogo.querySelector('[role="alert"]')?.textContent).toContain("Tardó demasiado");
      expect(dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')?.textContent).toBe("Reintentar");

      await act(async () => dialogo.querySelector("form")!.requestSubmit());
      expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
    } finally {
      timeoutSpy.mockRestore();
    }
  });

  it("reconoce el vencimiento en Safari cuando fetch lanza AbortError y TimeoutError queda en signal.reason", async () => {
    const controlador = new AbortController();
    const timeoutSpy = vi.spyOn(AbortSignal, "timeout").mockReturnValue(controlador.signal);
    vi.stubGlobal("fetch", vi.fn(async (_: string, init?: RequestInit) => {
      expect(init?.signal).toBe(controlador.signal);
      controlador.abort(new DOMException("The operation timed out.", "TimeoutError"));
      throw new DOMException("Fetch is aborted", "AbortError");
    }));

    try {
      await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat" } })));
      await act(async () => contenedor.querySelector("button")!.click());

      const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
      const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
      await act(async () => escribir(campo, "Tardó en Safari"));
      await act(async () => dialogo.querySelector("form")!.requestSubmit());

      expect(timeoutSpy).toHaveBeenCalledWith(15_000);
      expect(campo.value).toBe("Tardó en Safari");
      expect(dialogo.querySelector('[role="alert"]')?.textContent).toContain("Tardó demasiado");
      expect(dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')?.textContent).toBe("Reintentar");
    } finally {
      timeoutSpy.mockRestore();
    }
  });

  it("fija la pantalla y la referencia al empezar el borrador, aunque cambien antes de enviar", async () => {
    const cuerpos: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (_: string, init?: RequestInit) => {
      cuerpos.push(JSON.parse(String(init?.body)));
      return Response.json({ ok: true });
    }));

    await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat", turnoId: UUID_TURNO } })));
    await act(async () => contenedor.querySelector("button")!.click());

    let dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    let campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "Error en el mensaje del chat"));

    // Cierra sin enviar y el alumno navega a otra pantalla antes de reabrir y enviar.
    await act(async () => {
      dialogo.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    });
    await act(async () => raiz.render(h(BotonSugerencia, {
      contexto: { pantalla: "quiz", quizId: UUID_QUIZ, preguntaId: "coma-01", tema: "coma" },
    })));
    await act(async () => contenedor.querySelector("button")!.click());

    dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    expect(cuerpos[0]).toMatchObject({
      pantalla: "chat",
      turnoId: UUID_TURNO,
      texto: "Error en el mensaje del chat",
    });
    expect(cuerpos[0]).not.toHaveProperty("quizId");
    expect(cuerpos[0]).not.toHaveProperty("preguntaId");

    // Al enviar otra después, toma la pantalla actual.
    const enviarOtra = [...dialogo.querySelectorAll("button")].find((b) => b.textContent === "Enviar otra")!;
    await act(async () => enviarOtra.click());
    campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "Ahora sobre esta pregunta"));
    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    expect(cuerpos[1]).toMatchObject({
      pantalla: "quiz",
      quizId: UUID_QUIZ,
      preguntaId: "coma-01",
      tema: "coma",
    });
  });

  it("si el servidor no puede verificar la referencia (403 sinReferencia), permite enviar sin ella", async () => {
    const cuerpos: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (_: string, init?: RequestInit) => {
      const cuerpo = JSON.parse(String(init?.body));
      cuerpos.push(cuerpo);
      if (cuerpos.length === 1) {
        return Response.json(
          { error: "No se pudo verificar el mensaje. Puedes enviar tu sugerencia sin esa referencia.", sinReferencia: true },
          { status: 403 },
        );
      }
      return Response.json({ ok: true });
    }));

    await act(async () => raiz.render(h(BotonSugerencia, { contexto: { pantalla: "chat", turnoId: UUID_TURNO } })));
    await act(async () => contenedor.querySelector("button")!.click());

    const dialogo = document.querySelector<HTMLElement>('[role="dialog"]')!;
    const campo = dialogo.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => escribir(campo, "Un mensaje viejo"));
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    const botonEnviar = dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    expect(botonEnviar.textContent).toBe("Enviar sin referencia");
    expect(campo.value).toBe("Un mensaje viejo");

    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    expect(cuerpos).toHaveLength(2);
    expect(cuerpos[0]).toMatchObject({ pantalla: "chat", turnoId: UUID_TURNO });
    expect(cuerpos[1]).toMatchObject({ pantalla: "chat", texto: "Un mensaje viejo" });
    expect(cuerpos[1]).not.toHaveProperty("turnoId");
    expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
  });

  it("fija botones de al menos 44 px, tamaño 1rem en el campo y layout en línea para cabecera", () => {
    const css = readFileSync(join(process.cwd(), "components/sugerencia.css"), "utf8");
    expect(css).toMatch(/\.sugerencia-trigger\s*\{[^}]*min-height:\s*44px;[^}]*min-width:\s*44px;/);
    expect(css).toMatch(/\.pluma-exit\.sugerencia-trigger-cabecera\s*\{[^}]*display:\s*inline-flex;/);
    expect(css).toMatch(/\.sugerencia-textarea\s*\{[^}]*font-size:\s*1rem;/);
    expect(css).toMatch(/\.sugerencia-cerrar\s*\{[^}]*min-width:\s*44px;[^}]*min-height:\s*44px;/);
    expect(css).toMatch(/\.sugerencia-btn\s*\{[^}]*min-height:\s*44px;[^}]*min-width:\s*44px;/);
    expect(css).toContain(".sugerencia-trigger-cabecera .sugerencia-etiqueta");
    const corteCabecera = css.match(/@media\s*\(max-width:\s*(\d+)px\)\s*\{[^}]*\.pluma-exit\.sugerencia-trigger-cabecera/);
    expect(Number(corteCabecera?.[1])).toBeGreaterThanOrEqual(900);
  });
});
