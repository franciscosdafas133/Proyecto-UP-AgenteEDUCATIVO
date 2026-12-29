import { beforeEach, expect, it, vi } from "vitest";
import { datosPruebaActivos } from "./datos-prueba-estado";

const DOCENTE = "00000000-0000-4000-8000-00000000000d";
let respuesta: { count: number | null; error: { code: string } | null };
let conClave: boolean;

vi.mock("./supabase/servicio", () => ({
  crearServicio: () => conClave ? { from: () => ({ select: () => ({ or: async () => respuesta }) }) } : null,
}));

beforeEach(() => {
  conClave = true;
  respuesta = { count: 0, error: null };
  vi.spyOn(console, "error").mockImplementation(() => {});
});

it("dice si hay datos de prueba", async () => {
  expect(await datosPruebaActivos(DOCENTE)).toBe(false);
  respuesta.count = 3;
  expect(await datosPruebaActivos(DOCENTE)).toBe(true);
});

it("si no se pudo saber, no dice que no hay", async () => {
  expect(await datosPruebaActivos("")).toBeNull();
  respuesta = { count: null, error: { code: "57014" } };
  expect(await datosPruebaActivos(DOCENTE)).toBeNull();
  respuesta = { count: null, error: null };
  expect(await datosPruebaActivos(DOCENTE)).toBeNull();
  conClave = false;
  expect(await datosPruebaActivos(DOCENTE)).toBeNull();
});
