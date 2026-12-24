import { createElement as h, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  armarConversaciones, conteo, filtrar, nombreAlumno, nombreFormato, nombrePaso, opcionesDeFiltro, POR_PAGINA, SIN_VERSION, totalesEncuesta, type TurnoEquipo,
} from "./desarrollador";

type Respuesta = { data: unknown; error: { code: string } | null };
let base: Record<string, (argumentos: Record<string, unknown>) => unknown>;
let falla: Set<string>;
let pedidas: [string, Record<string, unknown>][];
const revalidar = vi.fn();

vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); },
  useRouter: () => ({ refresh: () => {} }),
}));
vi.mock("next/cache", () => ({ revalidatePath: (ruta: string) => revalidar(ruta) }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    rpc: async (nombre: string, argumentos: Record<string, unknown> = {}): Promise<Respuesta> => {
      pedidas.push([nombre, argumentos]);
      return falla.has(nombre) ? { data: null, error: { code: "42501" } } : { data: base[nombre]?.(argumentos) ?? [], error: null };
    },
  }),
}));

const id = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const hora = (minutos: number) => new Date(Date.UTC(2026, 11, 20, 15, minutos)).toISOString();

function turno(n: number, datos: Partial<TurnoEquipo> = {}): TurnoEquipo {
  return {
    turno_id: id(n), sesion_id: id(900), alumno: 7, ensayo: false, rol: "user", texto: `¿Duda ${n}?`, paginas: null, politica: null,
    creado: hora(n), valoracion: null, version: null, tipo_error: null, detalle: null, validado: null, causa: null, nota: null, resuelta: null, ...datos,
  };
}
const respuesta = (n: number, a: number, datos: Partial<TurnoEquipo> = {}) =>
  turno(n, { rol: "assistant", texto: `Respuesta ${n}`, politica: "respuesta_directa", paginas: { recuperados: [{ pagina: 12 }], pregunta_id: id(a) }, ...datos });

const dos = () => [
  turno(1, { valoracion: -1, tipo_error: "Acentuación", detalle: "falta una tilde" }),
  respuesta(2, 1, { version: "abc1234 v2", causa: "manual", nota: "Cita otra página", resuelta: false }),
  turno(3, { sesion_id: id(901), alumno: 12 }),
  respuesta(4, 3, { sesion_id: id(901), alumno: 12, politica: "no_tengo_soporte", paginas: { recuperados: [], pregunta_id: id(3) } }),
];

const encuesta = (respondieron: number) => ({
  momento: "entrada", respondieron, ensayos: 2, totales: respondieron < 5 ? null : { p1: { a: 4, b: 2 }, p2: { "18": 5, "9": 1 } },
  preguntas: [
    { id: "p1", parte: "Uso de IA", consigna: "¿Usas IA?", opciones: [{ id: "a", texto: "Sí" }, { id: "b", texto: "No" }, { id: "c", texto: "A veces" }] },
    { id: "p2", parte: "Sobre ti", consigna: "¿Qué edad tienes?" },
  ],
});
const ejercicio = {
  tema: "acentuacion", banco_id: id(700), ejercicio: 0, es_cierre: false, pregunta: "¿Cuál lleva tilde?", empezaron: 4, terminaron: 1, para_repasar: 1,
  vieron_solucion: 2, ayudas: { "0": 1, "4": 3 }, detenidos: { "principal:3": 2, "no_evaluable:nuevo": 1 },
};

beforeEach(() => {
  falla = new Set();
  pedidas = [];
  revalidar.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => {});
  base = {
    es_equipo: () => true,
    equipo_turnos: ({ p_sesion }) => dos().filter((fila) => !p_sesion || fila.sesion_id === p_sesion),
    equipo_encuesta: () => [encuesta(6)],
    equipo_practica: () => [ejercicio],
    equipo_quiz: () => [{ id: "coma-1", tema: "coma", formato: "eleccion", enunciado: "¿Dónde va la coma?", texto: null, intentos: 3, puntos: 4, maximo: 6, omitidos: 1 }],
    equipo_entregas: () => [{ momento: "entrada", alumno: 7 }],
    equipo_marcadas: () => [{ turno_id: id(2), sesion_id: id(900), alumno: 7, ensayo: false, texto: "Respuesta 2", creado: hora(2), version: "abc1234 v2", causa: "manual", nota: "Cita otra página", resuelta: false }],
  };
});

async function pintar(parametros: Record<string, string | string[]> = {}) {
  const { default: Desarrollador } = await import("@/app/desarrollador/page");
  const Pagina = () => Desarrollador({ searchParams: Promise.resolve(parametros) }) as unknown as ReactNode;
  const { prelude } = await prerenderToNodeStream(h(Pagina), { onError: (error) => { throw error; } });
  let html = "";
  for await (const parte of prelude) html += parte;
  return html.replace(/<!--.*?-->/g, "");
}

describe("quién entra a /desarrollador", () => {
  it.each([["no está en el equipo", () => { base.es_equipo = () => false; }], ["no se puede comprobar", () => { falla.add("es_equipo"); }]])(
    "si %s vuelve al inicio sin leer nada", async (_, preparar) => {
      preparar();
      const { default: Desarrollador } = await import("@/app/desarrollador/page");
      await expect(Desarrollador({ searchParams: Promise.resolve({ pestana: "encuesta" }) })).rejects.toThrow("redirect /");
      expect(pedidas.map(([nombre]) => nombre)).toEqual(["es_equipo"]);
    });
});

describe("las cuatro pestañas", () => {
  it("Conversaciones lista las más recientes primero, con número y sin datos personales", async () => {
    const html = await pintar();
    expect(html.indexOf("Alumno 12")).toBeLessThan(html.indexOf("Alumno 07"));
    expect(html).toContain("2 de 2 conversaciones");
    expect(html).not.toMatch(/@|user_id|codigo/);
    expect(html).not.toMatch(/line-clamp-2[^"]*block|block[^"]*line-clamp-2/);
    expect(html).toMatch(/<select[^>]*class="[^"]*h-11[^"]*appearance-none/);
    expect(pedidas).toContainEqual(["equipo_turnos", { p_ensayos: false, p_desde: 0 }]);
  });

  it("los ensayos se piden aparte", async () => {
    await pintar({ ensayos: "1" });
    expect(pedidas).toContainEqual(["equipo_turnos", { p_ensayos: true, p_desde: 0 }]);
  });

  it("abre una conversación con sus señales, versión, error por revisar y marca", async () => {
    const html = await pintar({ sesion: id(900) });
    for (const parte of ["Alumno 07", "¿Duda 1?", "Respuesta 2", "Pulgar abajo", "falta una tilde", "Es un error", "abc1234 v2", "Por corregir: Búsqueda en el manual"]) {
      expect(html).toContain(parte);
    }
    expect(html).toMatch(/min-h-11[^>]*>Es un error/);
    expect(html).toMatch(/min-h-11[^>]*>No lo es/);
    expect(html).toMatch(/<select[^>]*class="[^"]*h-11[^"]*appearance-none/);
    expect(html).not.toContain("¿Duda 3?");
  });

  it("una dirección con una conversación inválida no llega a la base", async () => {
    expect(await pintar({ sesion: "x" })).toContain("no existe o no tiene mensajes");
    expect(pedidas.map(([nombre]) => nombre)).toEqual(["es_equipo"]);
  });

  it("Encuesta muestra solo totales, también los de cero", async () => {
    const html = await pintar({ pestana: "encuesta" });
    expect(html).toContain("6 alumnos respondieron");
    expect(html).toContain("4 · 67 %");
    expect(html).toContain("0 · 0 %");
    expect(html).not.toMatch(/Alumno \d/);
  });

  it("Encuesta no da totales con menos de cinco respuestas", async () => {
    base.equipo_encuesta = () => [encuesta(4)];
    const html = await pintar({ pestana: "encuesta" });
    expect(html).toContain("al menos 5 alumnos");
    expect(html).not.toContain("¿Usas IA?");
  });

  it("Práctica y quiz aguanta un paso que todavía no conoce", async () => {
    const html = await pintar({ pestana: "practica" });
    expect(html).toContain("1 (25 %)");
    expect(html).toContain("en la pregunta, con la ayuda 3 (2); no_evaluable:nuevo (1)");
    expect(html).toContain("· Elección · coma-1");
    expect(html).toContain("67 %");
    expect(html).toContain("1 entrega");
  });

  it("Por corregir muestra lo marcado y lleva a la respuesta", async () => {
    const html = await pintar({ pestana: "corregir" });
    expect(html).toContain("Cita otra página");
    expect(html).toContain(`sesion=${id(900)}#t-${id(2)}`);
    expect(html).toMatch(/min-h-11[^>]*>Ver la conversación/);
  });

  it.each([["", "equipo_turnos"], ["encuesta", "equipo_encuesta"], ["practica", "equipo_practica"], ["corregir", "equipo_marcadas"]])(
    "si falla la lectura en «%s» avisa y no dice que está vacío", async (pestana, funcion) => {
      falla.add(funcion);
      const html = await pintar({ pestana });
      expect(html).toContain("falló la lectura");
      expect(html).not.toMatch(/Todavía no hay|No hay nada marcado|No hay prácticas/);
    });

  it("parte las listas en páginas", async () => {
    base.equipo_marcadas = ({ p_limite }) => Array.from({ length: Number(p_limite) }, (_, i) => ({
      turno_id: id(i), sesion_id: id(900), alumno: 1, ensayo: false, texto: "x", creado: hora(1), version: null, causa: "otra", nota: "", resuelta: false,
    }));
    const html = await pintar({ pestana: "corregir", pagina: "2" });
    expect(pedidas).toContainEqual(["equipo_marcadas", { p_desde: POR_PAGINA, p_limite: POR_PAGINA + 1 }]);
    expect(html.match(/Ver la conversación/g)).toHaveLength(POR_PAGINA);
    expect(html).toContain("pagina=1");
    expect(html).toContain("pagina=3");
  });

  it("lee todos los tramos cuando hay más de mil turnos", async () => {
    base.equipo_turnos = ({ p_desde }) => Array.from({ length: p_desde === 0 ? 1000 : 1 }, (_, i) => {
      const n = Number(p_desde) + i + 1;
      return turno(n, { sesion_id: id(5000 + n), creado: hora(0) });
    });
    const html = await pintar();
    expect(html).toContain("1001 de 1001 conversaciones");
    expect(html.match(/ mensaje</g)).toHaveLength(POR_PAGINA);
  });
});

describe("filtros", () => {
  const lista = () => armarConversaciones(dos());
  const sesiones = (filtro: Parameters<typeof filtrar>[1]) => filtrar(lista(), filtro).map((conversacion) => conversacion.alumno);

  it.each([
    [{ senal: "pulgar" }, [7]], [{ senal: "revisar" }, [7]], [{ senal: "respaldo" }, [12]], [{ error: "Acentuación" }, [7]],
    [{ version: "abc1234 v2" }, [7]], [{ version: SIN_VERSION }, [12]], [{ marcadas: "1" }, [7]], [{ marcadas: "1", version: SIN_VERSION }, []],
    [{ senal: "pulgar", version: SIN_VERSION }, []], [{}, [12, 7]],
  ])("%j", (filtro, esperado) => {
    expect(sesiones(filtro)).toEqual(esperado);
  });

  it("solo ofrece lo que aparece", () => {
    const { errores, versiones, temas } = opcionesDeFiltro(lista());
    expect(errores).toEqual([["Acentuación", "Acentuación"]]);
    expect(versiones).toEqual([["abc1234 v2", "abc1234 v2"], [SIN_VERSION, "sin versión"]]);
    expect(temas.map(([clave]) => clave)).toContain("acentuacion");
  });

  it("cada respuesta va con su pregunta aunque se regenere o se repita un tramo", () => {
    const filas = [...dos(), respuesta(5, 1), respuesta(5, 1)];
    const { casos } = armarConversaciones(filas).find((conversacion) => conversacion.alumno === 7)!;
    expect(casos.map((caso) => caso.respuestas.map((fila) => fila.turno_id))).toEqual([[id(2), id(5)]]);
  });
});

describe("textos y totales", () => {
  it("nombra al alumno por su número", () => {
    expect(nombreAlumno({ alumno: 7 })).toBe("Alumno 07");
    expect(nombreAlumno({ alumno: 123, ensayo: true })).toBe("Alumno 123 (ensayo)");
  });

  it("lee los pasos, los formatos y los conteos, también si llegan raros", () => {
    expect(["principal:0", "comprobacion:2", "cierre:0", "listo", "otro"].map(nombrePaso))
      .toEqual(["en la pregunta, sin ayuda", "en el caso parecido, con la ayuda 2", "en el cierre", "resuelto, sin pasar al siguiente", "otro"]);
    expect(["eleccion", "correccion", "puntuacion", "sopa", "tildes", "nuevo"].map(nombreFormato))
      .toEqual(["Elección", "Corrección", "Puntuación", "Sopa de letras", "Tildes", "nuevo"]);
    expect(conteo({ a: 1, b: 3 })).toEqual([["b", 3], ["a", 1]]);
    expect([null, [], "x"].map((dato) => conteo(dato))).toEqual([[], [], []]);
  });

  it("en las preguntas de número cada valor es una opción, en orden", () => {
    expect(totalesEncuesta(encuesta(6))[1].opciones).toEqual([{ id: "9", texto: "9", total: 1 }, { id: "18", texto: "18", total: 5 }]);
  });
});

describe("acciones", () => {
  const datos = (campos: Record<string, string>) => {
    const formulario = new FormData();
    for (const [clave, valor] of Object.entries(campos)) formulario.set(clave, valor);
    return formulario;
  };

  it("marca una respuesta con su causa y nota, y la quita sin causa", async () => {
    const { marcar } = await import("@/app/desarrollador/acciones");
    expect(await marcar(datos({ turno: id(2), causa: "tutor", nota: " Da la solución ", resuelta: "1" }))).toEqual({ ok: true });
    expect(await marcar(datos({ turno: id(2) }))).toEqual({ ok: true });
    expect(pedidas).toEqual([
      ["equipo_marcar", { p_turno: id(2), p_causa: "tutor", p_nota: "Da la solución", p_resuelta: true }],
      ["equipo_marcar", { p_turno: id(2), p_causa: null, p_nota: "", p_resuelta: false }],
    ]);
    expect(revalidar).toHaveBeenCalledWith("/desarrollador");
  });

  it("rechaza lo que no tiene forma válida sin llegar a la base", async () => {
    const { marcar, validarEtiqueta } = await import("@/app/desarrollador/acciones");
    for (const malo of [{ turno: "1", causa: "tutor", nota: "" }, { turno: id(2), causa: "inventada", nota: "" }, { turno: id(2), causa: "otra", nota: "x".repeat(2001) }]) {
      expect(await marcar(datos(malo))).toEqual({ ok: false });
    }
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "2" }))).toEqual({ ok: false });
    expect(pedidas).toEqual([]);
  });

  it("confirma un error de la IA y avisa si la base no lo permite", async () => {
    const { validarEtiqueta } = await import("@/app/desarrollador/acciones");
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "1" }))).toEqual({ ok: true });
    expect(pedidas).toEqual([["validar_etiqueta", { p_turno: id(1), p_ok: true }]]);
    falla.add("validar_etiqueta");
    revalidar.mockReset();
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "0" }))).toEqual({ ok: false });
    expect(revalidar).not.toHaveBeenCalled();
  });
});
