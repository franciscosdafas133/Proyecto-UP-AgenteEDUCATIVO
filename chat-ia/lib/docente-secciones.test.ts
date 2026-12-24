import { beforeEach, describe, expect, it, vi } from "vitest";
import { seleccionarSeccion } from "./docente-secciones";

const rpc = vi.fn();
const rpcServidor = vi.fn();
let usuario: { id: string } | null;
let conClave: boolean;
vi.mock("react", async (original) => ({ ...(await original<typeof import("react")>()), cache: <T>(fn: T) => fn }));
vi.mock("./supabase/server", () => ({ createClient: async () => ({ rpc, auth: { getUser: async () => ({ data: { user: usuario } }) } }) }));
vi.mock("./supabase/servicio", () => ({ crearServicio: () => conClave ? { rpc: rpcServidor } : null }));

const propias = [{ id: "seccion-a", nombre: "A" }, { id: "seccion-b", nombre: "B" }];

function respuesta() {
  const resultado = { data: [], error: null };
  return { range: async () => resultado, then: (ok: (valor: unknown) => unknown) => Promise.resolve(resultado).then(ok) };
}

describe("secciones de la sala docente", () => {
  beforeEach(() => {
    rpc.mockReset().mockImplementation(respuesta);
    rpcServidor.mockReset().mockImplementation(respuesta);
    usuario = { id: "docente-1" };
    conClave = true;
  });

  it("acepta una sección propia y deja todas las propias como opción explícita", () => {
    expect(seleccionarSeccion("seccion-a", propias)).toBe("seccion-a");
    expect(seleccionarSeccion("", propias)).toBeUndefined();
    expect(seleccionarSeccion(undefined, propias)).toBeUndefined();
  });

  it("rechaza secciones ajenas y parámetros repetidos sin convertirlos en todas", () => {
    expect(seleccionarSeccion("ajena", propias)).toBeNull();
    expect(seleccionarSeccion(["seccion-a", "seccion-b"], propias)).toBeNull();
  });

  it("envía la misma sección a todas las lecturas, y las que traen texto las pide el servidor a nombre de la docente", async () => {
    const sala = await import("./leer-sala");
    await sala.leerTurnos("seccion-b", 7);
    await sala.leerPruebasDocente("seccion-b", 7);
    await sala.leerPracticas("seccion-b", 7);
    await sala.leerQuiz(false, "seccion-b");
    await sala.leerFotos(true, "seccion-b");
    await sala.leerActivosQuiz(false, "seccion-b");
    expect(rpcServidor.mock.calls).toEqual(["turnos", "pruebas", "practicas"].map((que) =>
      ["sala_docente", { p_docente: "docente-1", p_que: que, p_seccion: "seccion-b", p_dias: 7 }]));
    expect(rpc.mock.calls.map(([nombre]) => nombre)).toEqual([
      "quiz_practico_docente", "fotos_docente", "foto_errores_docente", "activos_quiz_docente",
    ]);
    for (const [, argumentos] of rpc.mock.calls) expect(argumentos).toMatchObject({ p_seccion: "seccion-b" });
  });

  it("no envía sección al pedir todas las mías", async () => {
    const sala = await import("./leer-sala");
    await sala.leerTurnos();
    await sala.leerFotos(false);
    for (const [, argumentos] of [...rpc.mock.calls, ...rpcServidor.mock.calls]) expect(argumentos).not.toHaveProperty("p_seccion");
  });

  it.each([["sin sesión", () => { usuario = null; }], ["sin la clave del servidor", () => { conClave = false; }]])(
    "%s da error de lectura y no pide nada", async (_, quitar) => {
      quitar();
      const registro = vi.spyOn(console, "error").mockImplementation(() => {});
      const sala = await import("./leer-sala");
      expect(await sala.leerTurnos()).toMatchObject({ error: true, filas: [] });
      expect(registro).toHaveBeenCalledOnce();
      registro.mockRestore();
      expect(rpcServidor).not.toHaveBeenCalled();
    });
});
