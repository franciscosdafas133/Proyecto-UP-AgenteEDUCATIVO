// @vitest-environment jsdom

import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import { faltaAviso } from "@/lib/aviso-cliente";
import Consentimiento from "./Consentimiento";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
// jsdom no recarga: lo que hace faltaAviso se prueba en lib/aviso-cliente.test.ts.
vi.mock("@/lib/aviso-cliente", () => ({ faltaAviso: vi.fn(async () => true) }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("si la cuenta no está en la lista, al aceptar recarga la página en vez de mostrar el código del error", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ error: "inscripcion" }, { status: 403 })));
  const contenedor = document.createElement("div");
  const raiz = createRoot(contenedor);
  await act(async () => raiz.render(createElement(Consentimiento)));
  const aceptar = [...contenedor.querySelectorAll("button")].find((b) => b.textContent === "Aceptar")!;
  await act(async () => aceptar.click());

  expect(contenedor.querySelector('[role="alert"]')).toBeNull();
  expect(faltaAviso).toHaveBeenCalledOnce();
  expect(refresh).not.toHaveBeenCalled();
  await act(async () => raiz.unmount());
});
