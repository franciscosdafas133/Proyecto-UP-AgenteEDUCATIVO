// @vitest-environment jsdom

import { createElement as h, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Marcar } from "./Marcar";
import { Revisar } from "./Revisar";

const refresh = vi.fn();
const marcarMock = vi.fn<(datos: FormData) => Promise<{ ok: boolean }>>();
const validarMock = vi.fn<(datos: FormData) => Promise<{ ok: boolean }>>();

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/app/desarrollador/acciones", () => ({
  marcar: (datos: FormData) => marcarMock(datos),
  validarEtiqueta: (datos: FormData) => validarMock(datos),
}));

const TURNO = "00000000-0000-4000-8000-000000000002";
let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  refresh.mockReset();
  marcarMock.mockReset();
  validarMock.mockReset();
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

const boton = (texto: string) =>
  [...contenedor.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent?.trim() === texto)!;
const aviso = () => contenedor.querySelector("[role=status]")?.textContent ?? "";

describe("Marcar", () => {
  it("cambia de «Guardando…» a «Guardado.» sin otra interacción al resolverse", async () => {
    let resolver!: (valor: { ok: boolean }) => void;
    marcarMock.mockReturnValueOnce(new Promise((r) => { resolver = r; }));

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: null })));
    await act(async () => { boton("Guardar").click(); });

    expect(aviso()).toBe("Guardando…");
    expect(boton("Guardar").disabled).toBe(true);

    await act(async () => resolver({ ok: true }));

    expect(aviso()).toBe("Guardado.");
    expect(boton("Guardar").disabled).toBe(false);
  });

  it.each([
    ["devuelve ok: false", () => Promise.resolve({ ok: false })],
    ["falla la red", () => Promise.reject(new Error("sin red"))],
  ])("si %s, sale de «Guardando…», muestra error y conserva la nota", async (_, fallo) => {
    marcarMock.mockImplementationOnce(fallo);

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "Revisar p. 81", resuelta: false } })));
    await act(async () => { boton("Guardar").click(); });

    expect(aviso()).toBe("No se pudo guardar. Intenta de nuevo.");
    expect(boton("Guardar").disabled).toBe(false);
    expect(contenedor.querySelector("textarea")?.value).toBe("Revisar p. 81");
  });

  it("al quitar la marca avisa y limpia la nota y la casilla", async () => {
    marcarMock.mockResolvedValueOnce({ ok: true });

    await act(async () => raiz.render(h(Marcar, { turnoId: TURNO, marca: { causa: "manual", nota: "Nota", resuelta: true } })));
    await act(async () => { boton("Quitar la marca").click(); });

    expect(aviso()).toBe("Marca quitada.");
    expect(contenedor.querySelector("textarea")?.value).toBe("");
    expect(contenedor.querySelector<HTMLInputElement>("input[type=checkbox]")?.checked).toBe(false);
  });
});

describe("Revisar", () => {
  it("cambia de «Guardando…» a «Guardado.» sin otra interacción y refresca", async () => {
    let resolver!: (valor: { ok: boolean }) => void;
    validarMock.mockReturnValueOnce(new Promise((r) => { resolver = r; }));

    await act(async () => raiz.render(h(Revisar, { turnoId: TURNO, validado: null })));
    await act(async () => { boton("Es un error").click(); });

    expect(contenedor.textContent).toContain("✓ Error confirmado");
    expect(aviso()).toBe("Guardando…");
    expect(boton("Deshacer").disabled).toBe(true);
    expect(refresh).not.toHaveBeenCalled();

    await act(async () => resolver({ ok: true }));

    expect(aviso()).toBe("Guardado.");
    expect(boton("Deshacer").disabled).toBe(false);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it.each([
    ["devuelve ok: false", () => Promise.resolve({ ok: false })],
    ["falla la red", () => Promise.reject(new Error("sin red"))],
  ])("si %s, revierte el estado y muestra error sin quedarse en «Guardando…»", async (_, fallo) => {
    validarMock.mockImplementationOnce(fallo);

    await act(async () => raiz.render(h(Revisar, { turnoId: TURNO, validado: null })));
    await act(async () => { boton("No lo es").click(); });

    expect(aviso()).toBe("No se pudo guardar. Intenta de nuevo.");
    expect(boton("Es un error").disabled).toBe(false);
    expect(boton("No lo es").disabled).toBe(false);
    expect(refresh).not.toHaveBeenCalled();
  });
});
