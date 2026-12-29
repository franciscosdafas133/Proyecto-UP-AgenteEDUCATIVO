import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { deshacerTrabajado, marcarTrabajado } from "./refuerzos";

const refrescar = vi.hoisted(() => vi.fn());
const datosPrueba = vi.hoisted(() => vi.fn());
const escrito: unknown[] = [];
const filtros: unknown[] = [];
let error: { code: string } | null;
let borradas: { id: string }[];
/** La última marca que queda en la base al leerla después de escribir. */
let ultima: { id: string; fecha: string } | null;

vi.mock("next/cache", () => ({ revalidatePath: refrescar }));
vi.mock("@/lib/datos-prueba-estado", () => ({ datosPruebaActivos: datosPrueba }));
// Solo existe la sesión: si alguna acción usara la clave del servidor, fallaría.
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => { throw new Error("marcar no usa la clave del servidor"); } }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "docente-1" } } }) },
    from: (tabla: string) => ({
      insert: (fila: unknown) => ({ select: async () => {
        escrito.push([tabla, fila]);
        return { data: error ? null : [{ id: "r1", fecha: "2027-01-06" }], error };
      } }),
      select: () => {
        const lectura = {
          eq: (campo: string, valor: string) => { filtros.push([campo, valor]); return lectura; },
          order: () => lectura, limit: () => lectura, maybeSingle: async () => ({ data: ultima, error: null }),
        };
        return lectura;
      },
      delete: () => ({ eq: (campo: string, id: string) => ({ select: async () => {
        escrito.push([tabla, campo, id]);
        return { data: error ? null : borradas, error };
      } }) }),
    }),
  }),
}));

beforeEach(() => {
  escrito.length = 0;
  filtros.length = 0;
  ultima = null;
  // 11 p. m. del 6 de enero en Lima: en UTC ya es 7.
  vi.useFakeTimers({ now: new Date("2027-01-07T04:00:00Z"), toFake: ["Date"] });
  error = null;
  borradas = [{ id: "r1" }];
  refrescar.mockClear();
  datosPrueba.mockReset().mockResolvedValue(false);
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => { vi.useRealTimers(); });

const DE_HOY = { id: "r1", dia: "6 de enero", deHoy: true };
const DE_OTRO_DIA = { id: "r0", dia: "3 de enero", deHoy: false };

describe("marcar un refuerzo", () => {
  it("guarda la sección, el tema y las formas, sin fecha, y devuelve la marca con la que puso la base", async () => {
    expect(await marcarTrabajado("s1", "coma", ["tarea", "explicacion", "tarea", "inventada"])).toEqual({ ok: true, marca: DE_HOY });
    expect(escrito).toEqual([["refuerzos", { seccion_id: "s1", tema: "coma", formas: ["explicacion", "tarea"] }]]);
    expect(refrescar).toHaveBeenCalledWith("/docente");
  });

  it.each([["inventado", ["tarea"]], ["sin-tema", ["tarea"]], ["coma", []], ["coma", ["inventada"]], ["coma", null as unknown as string[]]])(
    "no manda a la base el tema «%s» con %j", async (tema, formas) => {
      expect((await marcarTrabajado("s1", tema, formas)).ok).toBe(false);
      expect(escrito).toEqual([]);
    });

  it("si ya estaba marcado hoy lo dice, devuelve esa marca y refresca", async () => {
    error = { code: "23505" };
    ultima = { id: "r1", fecha: "2027-01-06" };
    expect(await marcarTrabajado("s1", "coma", ["tarea"])).toEqual({ ok: false, mensaje: "Ya estaba marcado hoy.", marca: DE_HOY });
    expect(filtros).toEqual([["seccion_id", "s1"], ["tema", "coma"]]);
    expect(refrescar).toHaveBeenCalled();
  });

  // 42501: sección ajena, alumno o equipo. PGRST205: falta la migración.
  it.each(["42501", "PGRST205"])("con el error %s dice que no se guardó", async (code) => {
    error = { code };
    expect(await marcarTrabajado("s1", "coma", ["tarea"])).toEqual({ ok: false, mensaje: "No se pudo guardar. Inténtalo de nuevo." });
    expect((await deshacerTrabajado("s1", "coma", "r1")).ok).toBe(false);
    expect(refrescar).not.toHaveBeenCalled();
  });

  it.each([[true, "Apaga los datos de prueba para marcar."], [null, "No se pudo guardar. Inténtalo de nuevo."]])(
    "con los datos de prueba en %s no se guarda, aunque el pedido llegue; deshacer sí se puede", async (activos, mensaje) => {
      datosPrueba.mockResolvedValue(activos);
      expect(await marcarTrabajado("s1", "coma", ["tarea"])).toEqual({ ok: false, mensaje });
      expect(datosPrueba).toHaveBeenCalledWith("docente-1");
      expect(escrito).toEqual([]);
      expect((await deshacerTrabajado("s1", "coma", "r1")).ok).toBe(true);
    });

  it("si la marca ya es de ayer, dice que solo se deshace el mismo día y la devuelve", async () => {
    borradas = [];
    ultima = { id: "r0", fecha: "2027-01-03" };
    expect(await deshacerTrabajado("s1", "coma", "r0")).toEqual({ ok: false, mensaje: "Solo se puede deshacer el mismo día.", marca: DE_OTRO_DIA });
    expect(refrescar).toHaveBeenCalledWith("/docente");
  });

  it("deshacer borra ese registro, y si la base no borró nada no dice que sí", async () => {
    expect(await deshacerTrabajado("s1", "coma", "r1")).toEqual({ ok: true, marca: null });
    expect(escrito).toEqual([["refuerzos", "id", "r1"]]);
    borradas = [];
    expect(await deshacerTrabajado("s1", "coma", "ajeno")).toEqual({ ok: false, mensaje: "No se pudo deshacer.", marca: null });
  });

  it("al deshacer devuelve la de otro día, si queda", async () => {
    ultima = { id: "r0", fecha: "2027-01-03" };
    expect(await deshacerTrabajado("s1", "coma", "r1")).toEqual({ ok: true, marca: DE_OTRO_DIA });
    expect(filtros).toEqual([["seccion_id", "s1"], ["tema", "coma"]]);
  });
});
