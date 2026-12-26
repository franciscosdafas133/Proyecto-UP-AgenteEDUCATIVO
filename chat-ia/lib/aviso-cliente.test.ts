import { afterEach, describe, expect, it, vi } from "vitest";
import { faltaAviso } from "@/lib/aviso-cliente";

const reload = vi.fn();

afterEach(() => {
  reload.mockReset();
  vi.unstubAllGlobals();
});

describe("faltaAviso", () => {
  it.each(["aviso", "inscripcion"])("recarga la página si el servidor responde «%s»", async (error) => {
    vi.stubGlobal("window", { location: { reload } });
    const res = Response.json({ error }, { status: 403 });
    expect(await faltaAviso(res)).toBe(true);
    expect(reload).toHaveBeenCalledOnce();
    // El cuerpo sigue disponible para quien llamó.
    expect(await res.json()).toEqual({ error });
  });

  it("no recarga ante otros errores", async () => {
    vi.stubGlobal("window", { location: { reload } });
    expect(await faltaAviso(Response.json({ error: "Otra cosa" }, { status: 403 }))).toBe(false);
    expect(await faltaAviso(new Response("prohibido", { status: 403 }))).toBe(false);
    expect(await faltaAviso(Response.json({ error: "aviso" }, { status: 429 }))).toBe(false);
    expect(await faltaAviso(Response.json({ ok: true }))).toBe(false);
    expect(reload).not.toHaveBeenCalled();
  });
});
