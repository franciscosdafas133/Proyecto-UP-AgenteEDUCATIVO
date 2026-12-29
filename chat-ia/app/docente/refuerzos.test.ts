import { beforeEach, describe, expect, it, vi } from "vitest";
import { deshacerTrabajado, marcarTrabajado } from "./refuerzos";

const refrescar = vi.hoisted(() => vi.fn());
const escrito: unknown[] = [];
let error: { code: string } | null;
let borradas: { id: string }[];

vi.mock("next/cache", () => ({ revalidatePath: refrescar }));
// Solo existe la sesión: si alguna acción usara la clave del servidor, fallaría al importarla.
vi.mock("@/lib/supabase/servicio", () => { throw new Error("marcar no usa la clave del servidor"); });
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    from: (tabla: string) => ({
      insert: async (fila: unknown) => { escrito.push([tabla, fila]); return { error }; },
      delete: () => ({ eq: (campo: string, id: string) => ({ select: async () => {
        escrito.push([tabla, campo, id]);
        return { data: error ? null : borradas, error };
      } }) }),
    }),
  }),
}));

beforeEach(() => {
  escrito.length = 0;
  error = null;
  borradas = [{ id: "r1" }];
  refrescar.mockClear();
  vi.spyOn(console, "error").mockImplementation(() => {});
});

describe("marcar un refuerzo", () => {
  it("guarda la sección, el tema y las formas, sin fecha: la pone la base", async () => {
    expect(await marcarTrabajado("s1", "coma", ["tarea", "explicacion", "tarea", "inventada"])).toEqual({ ok: true });
    expect(escrito).toEqual([["refuerzos", { seccion_id: "s1", tema: "coma", formas: ["explicacion", "tarea"] }]]);
    expect(refrescar).toHaveBeenCalledWith("/docente");
  });

  it.each([["inventado", ["tarea"]], ["sin-tema", ["tarea"]], ["coma", []], ["coma", ["inventada"]], ["coma", null as unknown as string[]]])(
    "no manda a la base el tema «%s» con %j", async (tema, formas) => {
      expect((await marcarTrabajado("s1", tema, formas)).ok).toBe(false);
      expect(escrito).toEqual([]);
    });

  it("si ya estaba marcado hoy lo dice y refresca", async () => {
    error = { code: "23505" };
    expect(await marcarTrabajado("s1", "coma", ["tarea"])).toEqual({ ok: false, mensaje: "Ya estaba marcado hoy." });
    expect(refrescar).toHaveBeenCalled();
  });

  // 42501: sección ajena, alumno o equipo. PGRST205: falta la migración.
  it.each(["42501", "PGRST205"])("con el error %s dice que no se guardó", async (code) => {
    error = { code };
    expect(await marcarTrabajado("s1", "coma", ["tarea"])).toEqual({ ok: false, mensaje: "No se pudo guardar. Inténtalo de nuevo." });
    expect((await deshacerTrabajado("r1")).ok).toBe(false);
    expect(refrescar).not.toHaveBeenCalled();
  });

  it("deshacer borra ese registro, y si la base no borró nada no dice que sí", async () => {
    expect(await deshacerTrabajado("r1")).toEqual({ ok: true });
    expect(escrito).toEqual([["refuerzos", "id", "r1"]]);
    borradas = [];
    expect((await deshacerTrabajado("ajeno")).ok).toBe(false);
  });
});
