// @vitest-environment jsdom

import { act, createElement as h } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import FormularioDemo from "./formulario";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));
vi.mock("@/lib/supabase/client", () => ({ createClient: vi.fn() }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  document.body.replaceChildren();
});

it.each([
  ["reenviado", 204, "Si la cuenta existe, reenviamos el correo de confirmación."],
  ["una redirección al ingreso", 200, "No se pudo reenviar la confirmación. Intenta de nuevo en unos minutos."],
  ["confirmación apagada", 409, "La confirmación de correo no está activa."],
])("Reenviar confirmación: %s", async (_caso, status, aviso) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubEnv("NEXT_PUBLIC_CONFIRMAR_CORREO", "1");
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status })));
  const contenedor = document.body.appendChild(document.createElement("div"));
  const raiz = createRoot(contenedor);
  await act(async () => raiz.render(h(FormularioDemo, { destino: "/" })));
  const correo = contenedor.querySelector<HTMLInputElement>("#correo")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(correo, "demo@alum.up.edu.pe");
    correo.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const boton = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.trim() === "Reenviar confirmación")!;
  await act(async () => boton.click());
  expect(contenedor.querySelector('[role="status"]')?.textContent).toBe(aviso);
  await act(async () => raiz.unmount());
});
