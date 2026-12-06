import { describe, expect, it, vi } from "vitest";
import { leerHiloDocente, leerPanelDocente, leerTurnosDocente, seleccionarSeccion } from "./docente-secciones";

const propias = [{ id: "seccion-a", nombre: "A" }, { id: "seccion-b", nombre: "B" }];

describe("secciones de la sala docente", () => {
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
    const rpc = vi.fn();
    const cliente = { rpc };
    await leerPanelDocente(cliente, 120, "seccion-b");
    await leerTurnosDocente(cliente, 120, "seccion-b");
    await leerHiloDocente(cliente, "sesion-del-alumno", "seccion-b");
    expect(rpc.mock.calls).toEqual([
      ["turnos_docente", { p_dias: 120, p_seccion: "seccion-b" }],
      ["pruebas_docente", { p_seccion: "seccion-b" }],
      ["practicas_docente", { p_dias: 120, p_seccion: "seccion-b" }],
      ["quiz_practico_docente", { p_dias: 120, p_seccion: "seccion-b" }],
      ["fotos_docente", { p_seccion: "seccion-b" }],
      ["foto_errores_docente", { p_dias: 7, p_seccion: "seccion-b" }],
      ["turnos_docente", { p_dias: 120, p_seccion: "seccion-b" }],
      ["hilo_docente", { p_sesion: "sesion-del-alumno", p_seccion: "seccion-b" }],
    ]);
  });

  it("usa la firma original de las RPC al enviar todas mis secciones", async () => {
    const rpc = vi.fn();
    await leerPanelDocente({ rpc }, 120);
    expect(rpc.mock.calls.map(([, argumentos]) => JSON.parse(JSON.stringify(argumentos)))).toEqual([
      { p_dias: 120 }, {}, { p_dias: 120 }, { p_dias: 120 }, {}, { p_dias: 7 },
    ]);
  });
});
