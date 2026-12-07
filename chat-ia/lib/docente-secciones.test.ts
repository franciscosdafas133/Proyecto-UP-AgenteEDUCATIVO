import { beforeEach, describe, expect, it, vi } from "vitest";
import { seleccionarSeccion } from "./docente-secciones";

const rpc = vi.fn();
vi.mock("react", async (original) => ({ ...(await original<typeof import("react")>()), cache: <T>(fn: T) => fn }));
vi.mock("./supabase/server", () => ({ createClient: async () => ({ rpc }) }));

const propias = [{ id: "seccion-a", nombre: "A" }, { id: "seccion-b", nombre: "B" }];

function respuesta() {
  const resultado = { data: [], error: null };
  return { range: async () => resultado, then: (ok: (valor: unknown) => unknown) => Promise.resolve(resultado).then(ok) };
}

describe("secciones de la sala docente", () => {
  beforeEach(() => {
    rpc.mockReset().mockImplementation(respuesta);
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

  it("envía la misma sección a todas las métricas y al listado y detalle de conversaciones", async () => {
    const sala = await import("./leer-sala");
    await sala.leerTurnos("seccion-b");
    await sala.leerPruebasDocente("seccion-b");
    await sala.leerPracticas("seccion-b");
    await sala.leerQuiz(false, "seccion-b");
    await sala.leerFotos(true, "seccion-b");
    await sala.leerActivosQuiz(false, "seccion-b");
    await sala.leerHilo("sesion-del-alumno", "seccion-b");
    expect(rpc.mock.calls.map(([nombre]) => nombre)).toEqual([
      "turnos_docente", "pruebas_docente", "practicas_docente", "quiz_practico_docente",
      "fotos_docente", "foto_errores_docente", "activos_quiz_docente", "hilo_docente",
    ]);
    for (const [, argumentos] of rpc.mock.calls) expect(argumentos).toMatchObject({ p_seccion: "seccion-b" });
  });

  it("usa la firma original de las RPC al pedir todas mis secciones", async () => {
    const sala = await import("./leer-sala");
    await sala.leerTurnos();
    await sala.leerFotos(false);
    await sala.leerHilo("sesion-del-alumno");
    for (const [, argumentos] of rpc.mock.calls) expect(argumentos).not.toHaveProperty("p_seccion");
  });
});
