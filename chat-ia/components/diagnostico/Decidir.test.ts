// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { Decidir } from "./Decidir";

const refresh = vi.fn();
const decidir = vi.fn<(intento: string, decisiones: unknown) => Promise<"ok" | "cambio" | "error">>();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/app/desarrollador/diagnostico/acciones", () => ({ decidir: (intento: string, decisiones: unknown) => decidir(intento, decisiones) }));

const decisiones = [{ item: "e07", acierto: true, visto: null }];
let contenedor: HTMLDivElement;
let raiz: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  refresh.mockReset();
  decidir.mockReset();
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(Decidir, { intento: "uno", botones: [{ texto: "Correcta", decisiones }] })));
});
afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
});

const boton = () => contenedor.querySelector("button")!;
const aviso = () => contenedor.querySelector("[role=status]")?.textContent;

it("guarda, bloquea mientras tanto y pide la página nueva", async () => {
  let resolver!: (estado: "ok") => void;
  decidir.mockReturnValueOnce(new Promise((r) => { resolver = r; }));
  await act(async () => boton().click());
  expect([aviso(), boton().disabled, contenedor.querySelector("[data-sin-guardar]") !== null]).toEqual(["Guardando…", true, true]);
  await act(async () => resolver("ok"));
  expect([aviso(), boton().disabled, contenedor.querySelector("[data-sin-guardar]") !== null]).toEqual(["Guardado.", false, false]);
  expect(decidir).toHaveBeenCalledWith("uno", decisiones);
  expect(refresh).toHaveBeenCalledOnce();
});

it("si otra persona ya lo decidió lo dice y muestra lo que hay ahora", async () => {
  decidir.mockResolvedValueOnce("cambio");
  await act(async () => boton().click());
  expect(aviso()).toContain("Otra persona ya lo había decidido");
  expect(refresh).toHaveBeenCalledOnce();
});

it.each([["la base lo rechaza", () => Promise.resolve("error" as const)], ["falla la red", () => Promise.reject(new Error("sin red"))]])(
  "si %s, avisa y deja intentar otra vez", async (_, fallo) => {
    decidir.mockImplementationOnce(fallo);
    await act(async () => boton().click());
    expect([aviso(), boton().disabled]).toEqual(["No se pudo guardar. Intenta de nuevo.", false]);
    expect(refresh).not.toHaveBeenCalled();
  });
