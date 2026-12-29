import { expect, it, vi } from "vitest";

let filas: Record<string, unknown>[] = [];

// La consulta con `estado` pide solo los no terminados, como la ruta.
function consulta(columnas: string) {
  const abiertos = columnas.includes("estado");
  const nodo = {
    eq: () => nodo, order: () => nodo, limit: () => nodo,
    then: (ok: (valor: unknown) => unknown) => Promise.resolve({
      data: filas.filter((f) => !abiertos || !f.terminado)
        .map((f) => Object.fromEntries(columnas.split(", ").map((c) => [c, f[c]]))),
      error: null,
    }).then(ok),
  };
  return nodo;
}

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({ auth: { getUser: async () => ({ data: { user: { id: "alumno" } } }) } }),
}));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => ({ from: () => ({ select: consulta }) }) }));
vi.mock("@/lib/fecha-prueba", () => ({ leerFechaPrueba: async () => null, fechaDelTurno: async () => "2027-01-05", turnoPrueba: async () => ({}) }));

const item = { id: "i1", tema: "sustantivo", formato: "texto", enunciado: "Escribe el plural.", texto: "examen" };
const base = {
  secciones: [{ titulo: "Sustantivo", puntos: 1, items: [item] }], tiempos: [15, 20, 30],
  vistas: [{ ...item, campos: [{ id: "0", etiqueta: "Plural", opciones: [] }] }],
  respuestas: {}, posicion: 0, restante: 60_000, finaliza: Date.now() + 600_000, resultados: null, entregado: false,
};
const pendiente = { id: "i1", tema: "sustantivo", formato: "texto", puntos: 0, maximo: 1, tipoError: "", fraccion: 0,
  mal: [], faltas: [], explicacion: "", pendiente: "redaccion" };

it.each([
  ["en curso", false, base, false, false],
  ["en pausa", false, { ...base, finaliza: null }, false, false],
  ["sin empezar", false, { ...base, restante: null, finaliza: null }, false, true],
  ["entregado sin corregir", false, { ...base, finaliza: null, entregado: true }, true, false],
  ["entregado con una parte pendiente", false, { ...base, finaliza: null, entregado: true, resultados: [pendiente] }, true, false],
  ["terminado", true, null, true, false],
  ["ilegible", false, null, false, true],
])("GET /api/quiz distingue un quiz %s y conserva los datos de siempre", async (_, terminado, estado, entregado, sinEmpezar) => {
  const fila = { id: "q1", titulo: "Quiz", terminado, actualizado: "2027-01-05T10:00:00Z" };
  filas = [{ ...fila, version: 1, estado }];
  const { GET } = await import("./route");
  expect((await (await GET()).json()).intentos).toEqual([{ ...fila, entregado, sinEmpezar }]);
});
