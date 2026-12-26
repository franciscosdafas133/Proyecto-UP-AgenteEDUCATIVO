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
    const primero = botones[0];
    const ultimo = botones[botones.length - 1];

    // Shift+Tab desde el primero salta al último.
    primero.focus();
    await act(async () => {
      dialogo.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", shiftKey: true, bubbles: true, cancelable: true }));
    });
    expect(document.activeElement).toBe(ultimo);

    // Tab desde el último vuelve al primero.
    await act(async () => {
      dialogo.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true }));
    });
    expect(document.activeElement).toBe(primero);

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
    await act(async () => dialogo.querySelector("form")!.requestSubmit());

    expect(dialogo.querySelector('[role="alert"]')?.textContent).toContain("No pude guardar");
    expect(campo.value).toBe("El ejemplo tiene una errata");
    const botonEnviar = dialogo.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    expect(botonEnviar.textContent).toBe("Reintentar");

    await act(async () => dialogo.querySelector("form")!.requestSubmit());
    expect(cuerpos).toHaveLength(2);
    expect(cuerpos[0].solicitudId).toBe(cuerpos[1].solicitudId);
    expect(dialogo.textContent).toContain("Guardamos tu sugerencia");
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

  it("fija botones de al menos 44 px y colapsa la etiqueta de cabecera en pantallas angostas", () => {
    const css = readFileSync(join(process.cwd(), "components/sugerencia.css"), "utf8");
    expect(css).toMatch(/\.sugerencia-trigger\s*\{[^}]*min-height:\s*44px;[^}]*min-width:\s*44px;/);
    expect(css).toMatch(/\.sugerencia-cerrar\s*\{[^}]*min-width:\s*44px;[^}]*min-height:\s*44px;/);
    expect(css).toMatch(/\.sugerencia-btn\s*\{[^}]*min-height:\s*44px;[^}]*min-width:\s*44px;/);
    expect(css).toContain(".sugerencia-trigger-cabecera .sugerencia-etiqueta");
  });
});
