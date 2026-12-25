import { createElement as h, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  armarConversaciones, conteo, escribieron, filtrar, nombreAlumno, nombreFormato, nombrePaso, opcionesDeFiltro, POR_PAGINA, respuestasEncuesta, SIN_VERSION, totalesEncuesta,
  turnoQueCumple, usoPorSemana, type FilaAlumno, type TurnoEquipo,
} from "./desarrollador";

type Respuesta = { data: unknown; error: { code: string } | null };
let base: Record<string, (argumentos: Record<string, unknown>) => unknown>;
let falla: Set<string>;
let pedidas: [string, Record<string, unknown>][];
let galletas: Map<string, string>;
const revalidar = vi.fn();

vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); },
  useRouter: () => ({ refresh: () => {} }),
  usePathname: () => "/desarrollador",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (nombre: string) => galletas.has(nombre) ? { value: galletas.get(nombre) } : undefined,
    set: (nombre: string, valor: string) => void galletas.set(nombre, valor),
    delete: (nombre: string) => void galletas.delete(nombre),
  }),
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
    creado: hora(n), valoracion: null, version: null, tipo_error: null, detalle: null, validado: null, causa: null, nota: null, resuelta: null, sin_respaldo: false, ...datos,
  };
}
const respuesta = (n: number, a: number, datos: Partial<TurnoEquipo> = {}) =>
  turno(n, { rol: "assistant", texto: `Respuesta ${n}`, politica: "respuesta_directa", paginas: { recuperados: [{ pagina: 12 }], pregunta_id: id(a) }, ...datos });

const dos = () => [
  turno(1, { valoracion: -1, tipo_error: "Acentuación", detalle: "falta una tilde" }),
  respuesta(2, 1, { version: "abc1234 v2", causa: "manual", nota: "Cita otra página", resuelta: false }),
  turno(3, { sesion_id: id(901), alumno: 12 }),
  respuesta(4, 3, { sesion_id: id(901), alumno: 12, politica: "explicar", sin_respaldo: true, paginas: { recuperados: [], pregunta_id: id(3) } }),
];

const encuesta = (respondieron: number) => ({
  momento: "entrada", respondieron, totales: respondieron === 0 ? {} : { p1: { a: 4, b: 2 }, p2: { "18": 5, "9": 1 } },
  respuestas: respondieron === 0 ? [] : [{ alumno: 7, encuesta: { p1: "b", p2: "18" } }],
  preguntas: [
    { id: "p1", parte: "Uso de IA", consigna: "¿Usas IA?", opciones: [{ id: "a", texto: "Sí" }, { id: "b", texto: "No" }, { id: "c", texto: "A veces" }] },
    { id: "p2", parte: "Sobre ti", consigna: "¿Qué edad tienes?" },
  ],
});
const ejercicio = {
  tema: "acentuacion", banco_id: id(700), ejercicio: 0, es_cierre: false, pregunta: "¿Cuál lleva tilde?", empezaron: 4, terminaron: 1, para_repasar: 1,
  vieron_solucion: 2, ayudas: { "0": 1, "4": 3 }, detenidos: { "principal:3": 2, "no_evaluable:nuevo": 1 },
};

const cuenta = (alumno: number | null, datos: Partial<FilaAlumno> = {}): FilaAlumno => ({
  alumno, ensayo: false, nombre: null, codigo: null, correo: `cuenta${alumno}@alum.up.edu.pe`, escribio: null, ultima: null, conversaciones: 0, mensajes: 0, practicas: 0, quizzes: 0, errores: 0, ...datos,
});
const ahora = () => new Date().toISOString();
const detalle = {
  alumno: 7, ensayo: false, nombre: "Ana Inventada", codigo: "20270007", correo: "ana@alum.up.edu.pe",
  conversaciones: [{ sesion_id: id(900), ultimo: hora(4), mensajes: 2, primera: "¿Duda 1?", ultimo_turno: id(3) }],
  practicas: [{ id: id(800), tema: "acentuacion", terminado: true, actualizado: hora(1), eventos: [{ id: 1, fase: "principal", caso: 0, accion: "responder", nivel: 2, resultado: "para_repasar", texto: "mi respuesta" }] }],
  quizzes: [{ id: id(801), titulo: "Mi quiz", terminado: true, actualizado: hora(1), preguntas: [
    { id: "q1", enunciado: "¿Dónde va?", texto: null, respuesta: { r: "aquí" }, puntos: 1, maximo: 2, pendiente: false },
    { id: "q2", enunciado: "¿Y esta?", texto: null, respuesta: null, puntos: null, maximo: null, pendiente: null }] }],
  errores: [{ turno_id: id(1), sesion_id: id(900), creado: hora(1), tipo_error: "Acentuación", detalle: "falta", validado: null, texto: "¿Duda 1?" },
    { turno_id: id(3), sesion_id: id(900), creado: hora(1), tipo_error: "Coma", detalle: null, validado: false, texto: "¿Duda 3?" }],
  pruebas: [{ momento: "entrada", empezado: hora(1), entregado: hora(2), encuesta_entregada: hora(3), preguntas: encuesta(1).preguntas, encuesta: { p1: "b" } }],
  uso: [{ dia: "2026-12-20", mensajes: 2, practicas: 1, quizzes: 1 }, { dia: "2027-01-05", mensajes: 3, practicas: 0, quizzes: 0 }],
};

beforeEach(() => {
  galletas = new Map();
  falla = new Set();
  pedidas = [];
  revalidar.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => {});
  base = {
    es_equipo: () => true,
    centro_turnos: ({ p_sesion }) => dos().filter((fila) => !p_sesion || fila.sesion_id === p_sesion),
    centro_encuesta: () => [encuesta(6)],
    centro_alumnos: () => [
      cuenta(7, { nombre: "Ana Inventada", codigo: "20270007", correo: "ana@alum.up.edu.pe", escribio: ahora(), ultima: ahora(), conversaciones: 1, mensajes: 2 }),
      cuenta(12, { nombre: "Beto Ficticio" }), cuenta(3, { nombre: "Equipo Uno", ensayo: true, escribio: ahora() }), cuenta(null, { correo: "sinentrar@alum.up.edu.pe" }),
      cuenta(null, { nombre: "Carla Supuesta", codigo: "20270009" }),
    ],
    centro_inicio: () => ({ pulgar: 3, revisar: 4, respaldo: 5, marcas: 6, ultimos: [{ turno_id: id(1), sesion_id: id(900), alumno: 7, ensayo: false, texto: "¿Duda 1?", creado: hora(1) }] }),
    centro_alumno: () => detalle,
    centro_marcar: () => ({ guardada: true }),
    centro_pulso: () => "r1 e1 s2 b2",
    diagnostico_leer: () => ({ activa: true, formas: [], personas: [{ numero: 7, nombre: "Nombre De Google", correo: "ana@alum.up.edu.pe", inscrito: true, ingreso: true, ensayo: false, intento: null }] }),
    equipo_practica: () => [ejercicio],
    equipo_quiz: () => [{ id: "coma-1", tema: "coma", formato: "eleccion", enunciado: "¿Dónde va la coma?", texto: null, intentos: 3, puntos: 4, maximo: 6, omitidos: 1 }],
    equipo_entregas: () => [{ momento: "entrada", alumno: 7 }],
    centro_marcadas: () => [{ turno_id: id(2), sesion_id: id(900), alumno: 7, ensayo: false, texto: "**Respuesta** 2", creado: hora(2), version: "abc1234 v2", causa: "manual", nota: "Cita otra página", resuelta: false }],
  };
});

async function dibujar(Pagina: () => unknown) {
  const { prelude } = await prerenderToNodeStream(h(Pagina as () => ReactNode), { onError: (error) => { throw error; } });
  let html = "";
  for await (const parte of prelude) html += parte;
  return html.replace(/<!--.*?-->/g, "").replaceAll("\u00a0", " ");
}
type Parametros = Record<string, string | string[]>;
async function pintar(parametros: Parametros = { pestana: "conversaciones" }) {
  const { default: Desarrollador } = await import("@/app/desarrollador/page");
  return dibujar(() => Desarrollador({ searchParams: Promise.resolve(parametros) }));
}
async function pintarAlumnos(parametros: Parametros = {}) {
  const { default: Alumnos } = await import("@/app/desarrollador/alumnos/page");
  return dibujar(() => Alumnos({ searchParams: Promise.resolve(parametros) }));
}
async function pintarAlumno(numero = "7") {
  const { default: Alumno } = await import("@/app/desarrollador/alumnos/[numero]/page");
  return dibujar(() => Alumno({ params: Promise.resolve({ numero }) }));
}
async function pintarDiagnostico(parametros: Parametros = { vista: "alumnos" }) {
  const { default: Diagnostico } = await import("@/app/desarrollador/diagnostico/page");
  return dibujar(() => Diagnostico({ searchParams: Promise.resolve(parametros) }));
}
async function pintarMarco() {
  const { default: Marco } = await import("@/app/desarrollador/layout");
  return dibujar(() => Marco({ children: "CONTENIDO" }));
}

describe("quién entra a /desarrollador", () => {
  const partes: [string, () => Promise<unknown>][] = [
    ["la página", async () => (await import("@/app/desarrollador/page")).default({ searchParams: Promise.resolve({ pestana: "encuesta" }) })],
    ["los alumnos", async () => (await import("@/app/desarrollador/alumnos/page")).default({ searchParams: Promise.resolve({}) })],
    ["un alumno", async () => (await import("@/app/desarrollador/alumnos/[numero]/page")).default({ params: Promise.resolve({ numero: "7" }) })],
    ["la prueba de entrada", async () => (await import("@/app/desarrollador/diagnostico/page")).default({ searchParams: Promise.resolve({}) })],
    ["la cabecera", async () => (await import("@/app/desarrollador/layout")).default({ children: "x" })],
  ];
  it.each(partes)("%s vuelve al inicio sin leer nada si no es del equipo o no se puede comprobar", async (_, abrir) => {
    base.es_equipo = () => false;
    await expect(abrir()).rejects.toThrow("redirect /");
    falla.add("es_equipo");
    await expect(abrir()).rejects.toThrow("redirect /");
    expect(pedidas.map(([nombre]) => nombre)).toEqual(["es_equipo", "es_equipo"]);
  });

  it("el pulso solo responde a quien la base deja, sin guardarse en ningún lado", async () => {
    const { GET } = await import("@/app/api/desarrollador/pulso/route");
    const bien = await GET();
    expect([bien.status, await bien.json(), bien.headers.get("cache-control")]).toEqual([200, { pulso: "r1 e1 s2 b2" }, "no-store"]);
    falla.add("centro_pulso");
    const mal = await GET();
    expect(mal.status).toBe(403);
    expect(await mal.text()).not.toContain("r1 e1 s2 b2");
  });
});

describe("Inicio", () => {
  it("cada número abre su lista ya filtrada", async () => {
    const html = await pintar({});
    const cifras = [...html.matchAll(/<a[^>]*href="([^"]*)"><span[^>]*>(\d+)<\/span>/g)].map(([, href, n]) => [n, href.replaceAll("&amp;", "&")]);
    expect(cifras).toEqual([
      ["1", "/desarrollador/alumnos?escribio=10m"], ["1", "/desarrollador/alumnos?escribio=hoy"],
      ["3", "/desarrollador?pestana=conversaciones&senal=pulgar"], ["4", "/desarrollador?pestana=conversaciones&senal=revisar"],
      ["5", "/desarrollador?pestana=conversaciones&senal=respaldo"], ["6", "/desarrollador?pestana=corregir"],
    ]);
    expect(html).toContain("marcas por corregir");
    base.centro_inicio = () => ({ pulgar: 0, revisar: 0, respaldo: 0, marcas: 1, ultimos: [] });
    expect(await pintar({})).toContain(">marca por corregir<");
    expect(html).toContain("Ana Inventada");
    expect(html).toContain(`sesion=${id(900)}#t-${id(1)}`);
    expect(pedidas.map(([nombre]) => nombre)).not.toContain("centro_turnos");
  });

  it("si falla una lectura avisa y no muestra ceros", async () => {
    falla.add("centro_inicio").add("centro_alumnos");
    const html = await pintar({});
    expect(html.match(/falló la lectura/g)).toHaveLength(3);
    expect(html).not.toMatch(/tabular-nums/);
  });
});

describe("Alumnos", () => {
  it("salen todos, también sin actividad y quien no ha entrado; los ensayos aparte", async () => {
    const html = await pintarAlumnos();
    for (const parte of ["Ana Inventada", "1 conversación · 2 mensajes", "Beto Ficticio", "Sin actividad", "sinentrar@alum.up.edu.pe", "Carla Supuesta · 20270009", "Todavía no entra", ">2 con cuenta · 2 por entrar<"]) expect(html).toContain(parte);
    expect(html).not.toContain("Equipo Uno");
    expect(await pintarAlumnos({ ensayos: "1" })).toContain("Equipo Uno");
  });

  it("se filtra por quién escribió", async () => {
    const html = await pintarAlumnos({ escribio: "10m" });
    expect(html).toContain("Ana Inventada");
    expect(html).not.toContain("Beto Ficticio");
  });

  it("la página de cada uno reúne todo lo suyo", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2027-01-12T15:00:00Z") });
    const html = await pintarAlumno().finally(() => vi.useRealTimers());
    expect(html).toMatch(/>Entregada<\/dt><dd[^>]*>20 dic\. 2026, 10:02/);
    expect(html.match(/Prueba de entrada/g)).toHaveLength(1);
    expect(html).not.toContain("Semana 3");
    for (const parte of ["Ana Inventada", "ana@alum.up.edu.pe", "Antes del curso", "Semana 2", "¿Duda 1?", "Por revisar", "Acentuación",
      "«mi respuesta»", "para repasar", "Mi quiz", "aquí", "1 de 2 puntos", "Errores que detectó la IA (1)", "Descartado", `sesion=${id(900)}#t-${id(3)}`, "en blanco", "¿Usas IA?", "Sin responder"]) expect(html).toContain(parte);
    expect(pedidas).toContainEqual(["centro_alumno", { p_alumno: 7 }]);
  });

  it("un número que no existe o no es un número no rompe, y una falla no dice que no existe", async () => {
    expect(await pintarAlumno("x")).toContain("no existe");
    expect(pedidas.map(([nombre]) => nombre)).toEqual(["es_equipo"]);
    falla.add("centro_alumno");
    const html = await pintarAlumno();
    expect(html).toContain("falló la lectura");
    expect(html).not.toContain("no existe");
  });
});

describe("quién es cada alumno", () => {
  const PERSONAL = /Inventada|Ficticio|Supuesta|Google|Equipo Uno|2027000|@/;
  const todas = () => Promise.all([
    pintar({}), pintar(), pintar({ sesion: id(900) }), pintar({ pestana: "encuesta" }), pintar({ pestana: "practica" }), pintar({ pestana: "corregir" }),
    pintarAlumnos(), pintarAlumno(), pintarDiagnostico(),
  ]);

  it("todas las páginas muestran el mismo nombre y código; sin lista, el nombre o el correo y ningún código", async () => {
    for (const html of await todas()) expect(html).toContain("Ana Inventada · 20270007<");
    const sinLista = (nombre: string | null) => {
      base.centro_alumnos = () => [cuenta(7, { nombre, correo: "ana@alum.up.edu.pe" })];
      base.centro_alumno = () => ({ ...detalle, nombre, codigo: null });
      return todas();
    };
    for (const html of await sinLista("Ana Google")) expect(html).toMatch(/>Ana Google</);
    for (const html of await sinLista(null)) expect(html).toMatch(/>ana@alum\.up\.edu\.pe</);
  });

  it("ocultos, no queda ningún nombre, código ni correo en ninguna parte del HTML", async () => {
    for (const html of await todas()) expect(html).toMatch(PERSONAL);
    galletas.set("eduka_ocultar_nombres", "1");
    for (const html of await todas()) {
      expect(html).not.toMatch(PERSONAL);
      expect(html).toContain("Alumno 07");
    }
    expect(await pintarAlumnos()).toContain("Buscar por número");
    expect(await pintarDiagnostico()).not.toMatch(PERSONAL);
    expect(await pintarAlumnos({ ensayos: "1" })).not.toMatch(PERSONAL);
  });

  it("el botón lo recuerda y lo quita, solo para el equipo", async () => {
    const { ocultarNombres } = await import("@/app/desarrollador/acciones");
    const pedir = (ocultar: string) => { const datos = new FormData(); datos.set("ocultar", ocultar); return ocultarNombres(datos); };
    const marco = await pintarMarco();
    expect(marco).toContain("Ocultar nombres");
    expect(marco).toMatch(/href="\/pruebas"[^>]*>Modo de pruebas</);
    await pedir("1");
    expect(galletas.get("eduka_ocultar_nombres")).toBe("1");
    expect(await pintarMarco()).toContain("Mostrar nombres");
    await pedir("");
    expect(galletas.size).toBe(0);
    base.es_equipo = () => false;
    await pedir("1");
    expect(galletas.size).toBe(0);
  });

  it("si no se pueden leer los nombres, quedan los números", async () => {
    falla.add("centro_alumnos");
    expect(await pintar()).toContain("Alumno 07");
  });
});

describe("la prueba de entrada dentro del marco", () => {
  it("un solo título y un solo «main», sin otra cabecera ni otra altura de pantalla", async () => {
    for (const parametros of [{}, { vista: "alumnos" }, { momento: "salida" }] as Parametros[]) {
      const html = await pintarDiagnostico(parametros);
      expect(html.match(/<main/g)).toHaveLength(1);
      expect(html).not.toMatch(/<h1|<header|min-h-dvh/);
    }
    expect((await pintarMarco()).match(/<h1/g)).toHaveLength(1);
  });
});

describe("las pestañas", () => {
  it("Conversaciones lista las más recientes primero, con nombre y sin correos, y los filtros van cerrados", async () => {
    const html = await pintar();
    expect(html.indexOf("Beto Ficticio")).toBeLessThan(html.indexOf("Ana Inventada"));
    expect(html).toContain("2 de 2 conversaciones");
    expect(html).toContain('data-mensajes="r1 s2"');
    expect(html).not.toMatch(/@|user_id|codigo"/);
    expect(html).not.toMatch(/<details[^>]* open/);
    expect(html).not.toMatch(/filtros?</);
    expect(html).not.toMatch(/line-clamp-2[^"]*block|block[^"]*line-clamp-2/);
    expect(html).toMatch(/<select[^>]*class="[^"]*h-11[^"]*appearance-none/);
    expect(pedidas).toContainEqual(["centro_turnos", { p_ensayos: false, p_desde: 0 }]);
  });

  it("«Filtrar» dice cuántos hay puestos", async () => {
    const html = await pintar({ pestana: "conversaciones", senal: "pulgar", marcadas: "1" });
    expect(html).toMatch(/<summary[^>]*>Filtrar<span[^>]*>2 filtros/);
    expect(html).toContain("Quitar filtros");
    expect(await pintar({ pestana: "conversaciones", senal: "pulgar" })).toMatch(/>1 filtro</);
  });

  it("cada conversación filtrada abre en el mensaje que la hizo salir, y sin filtro en el último", async () => {
    const abre = async (filtro: Parametros) =>
      [...(await pintar({ pestana: "conversaciones", ...filtro })).matchAll(/sesion=[^"]*#t-([^"]*)"/g)].map(([, turnoId]) => turnoId);
    expect(await abre({ senal: "respaldo" })).toEqual([id(4)]);
    expect(await abre({ marcadas: "1" })).toEqual([id(2)]);
    expect(await abre({ senal: "pulgar" })).toEqual([id(1)]);
    expect(await abre({})).toEqual([id(3), id(1)]);
  });

  it("la lista dice cuál tiene una respuesta sin respaldo", async () => {
    const filas = (await pintar()).split("<li ").slice(1);
    expect(filas.map((fila) => fila.includes(">Sin respaldo<"))).toEqual([true, false]);
  });

  it("los ensayos se piden aparte", async () => {
    expect(await pintar({ pestana: "conversaciones", ensayos: "1" })).toContain('data-mensajes="e1 s2"');
    expect(pedidas).toContainEqual(["centro_turnos", { p_ensayos: true, p_desde: 0 }]);
  });

  it("abre una conversación con sus señales, versión, error por revisar y marca", async () => {
    const html = await pintar({ sesion: id(900) });
    for (const parte of ["Ana Inventada", "/desarrollador/alumnos/7", "¿Duda 1?", "Respuesta 2", "Pulgar abajo", "falta una tilde", "Es un error", "Versión abc1234 ·", "Por corregir: Búsqueda en el manual"]) {
      expect(html).toContain(parte);
    }
    expect(html).toMatch(/min-h-11[^>]*>Es un error/);
    expect(html).toMatch(/min-h-11[^>]*>No lo es/);
    expect(html).toMatch(/<select[^>]*class="[^"]*h-11[^"]*appearance-none/);
    expect(html).not.toContain("¿Duda 3?");
  });

  it("una dirección con una conversación inválida no llega a la base", async () => {
    expect(await pintar({ sesion: "x" })).toContain("no existe o no tiene mensajes");
    expect(pedidas.map(([nombre]) => nombre)).not.toContain("centro_turnos");
  });

  it("Encuesta muestra los totales, también los de cero, y lo que contestó cada uno", async () => {
    const html = await pintar({ pestana: "encuesta" });
    for (const parte of ["Encuesta de la prueba de entrada", "6 personas respondieron", "4 · 67 %", "0 · 0 %", "Respuestas de cada alumno", "Ana Inventada"]) expect(html).toContain(parte);
    expect(html).toMatch(/¿Usas IA\?<\/dt><dd[^>]*>No</);
    expect(pedidas).toContainEqual(["centro_encuesta", { p_ensayos: false }]);
  });

  it("Encuesta da totales desde la primera entrega", async () => {
    base.centro_encuesta = () => [encuesta(1)];
    expect(await pintar({ pestana: "encuesta" })).toContain("¿Usas IA?");
    base.centro_encuesta = () => [encuesta(0)];
    expect(await pintar({ pestana: "encuesta" })).toContain("Nadie la ha entregado");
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
    expect(html).toContain("<b>Nota:</b> Cita otra página");
    expect(html).toContain("<strong>Respuesta</strong> 2");
    expect(html).not.toContain("**");
    expect(pedidas).toContainEqual(["centro_marcadas", { p_ensayos: false, p_resueltas: false, p_desde: 0, p_limite: POR_PAGINA + 1 }]);
    expect(html).toContain(`sesion=${id(900)}#t-${id(2)}`);
    expect(html).toMatch(/min-h-11[^>]*>Ver la conversación/);
  });

  it.each([["conversaciones", "centro_turnos"], ["encuesta", "centro_encuesta"], ["practica", "equipo_practica"], ["corregir", "centro_marcadas"]])(
    "si falla la lectura en «%s» avisa y no dice que está vacío", async (pestana, funcion) => {
      falla.add(funcion);
      const html = await pintar({ pestana });
      expect(html).toContain("falló la lectura");
      expect(html).not.toMatch(/Todavía no hay|No hay nada por corregir|No hay prácticas/);
    });

  it("parte las listas en páginas", async () => {
    base.centro_marcadas = ({ p_limite }) => Array.from({ length: Number(p_limite) }, (_, i) => ({
      turno_id: id(i), sesion_id: id(900), alumno: 1, ensayo: false, texto: "x", creado: hora(1), version: null, causa: "otra", nota: "", resuelta: false,
    }));
    const html = await pintar({ pestana: "corregir", pagina: "2" });
    expect(pedidas).toContainEqual(["centro_marcadas", { p_ensayos: false, p_resueltas: false, p_desde: POR_PAGINA, p_limite: POR_PAGINA + 1 }]);
    expect(html.match(/Ver la conversación/g)).toHaveLength(POR_PAGINA);
    expect(html).toContain("pagina=1");
    expect(html).toContain("pagina=3");
  });

  it("lee todos los tramos cuando hay más de mil turnos", async () => {
    base.centro_turnos = ({ p_desde }) => Array.from({ length: p_desde === 0 ? 1000 : 1 }, (_, i) => {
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

  it("abre en el caso más reciente que cumple, no en el último mensaje", () => {
    const [conversacion] = armarConversaciones([
      turno(1, { valoracion: -1 }), respuesta(2, 1), turno(3, { valoracion: -1, tipo_error: "Coma" }), respuesta(4, 3, { causa: "otra", version: "abc" }),
      respuesta(5, 3), turno(6), respuesta(7, 6),
    ]);
    const abre = (filtro: Parameters<typeof filtrar>[1]) => turnoQueCumple(conversacion, filtro);
    expect([{ senal: "pulgar" }, { senal: "revisar" }, { error: "Coma" }, { marcadas: "1" }, { version: "abc" }, { senal: "pulgar", marcadas: "1" }, {}].map(abre))
      .toEqual([id(3), id(3), id(3), id(4), id(4), id(3), id(6)]);
    expect(abre({ senal: "respaldo" })).toBeUndefined();
  });

  it("cada respuesta va con su pregunta aunque se regenere o se repita un tramo", () => {
    const filas = [...dos(), respuesta(5, 1), respuesta(5, 1)];
    const { casos } = armarConversaciones(filas).find((conversacion) => conversacion.alumno === 7)!;
    expect(casos.map((caso) => caso.respuestas.map((fila) => fila.turno_id))).toEqual([[id(2), id(5)]]);
  });
});

describe("textos y totales", () => {
  it("quién escribió: diez minutos justos cuentan y el día es el de Lima", () => {
    const filas = [cuenta(1, { escribio: "2027-01-05T04:30:00Z" }), cuenta(2, { escribio: "2027-01-05T05:30:00Z" }), cuenta(3)];
    const quienes = (periodo: string, momento: string) => escribieron(filas, periodo, new Date(momento)).map(({ alumno }) => alumno);
    expect(quienes("hoy", "2027-01-05T12:00:00Z")).toEqual([2]);
    expect(quienes("10m", "2027-01-05T05:40:00Z")).toEqual([2]);
    expect(quienes("10m", "2027-01-05T05:40:01Z")).toEqual([]);
  });

  it("la fecha dice «Hoy» en Lima y el año solo si es otro", async () => {
    const { cuando } = await import("@/components/desarrollador/Vistas");
    const ahora = new Date("2027-01-06T01:00:00Z"); // 5 de enero, 8 p. m. en Lima
    expect(["2027-01-06T00:44:00Z", "2027-01-05T04:59:00Z", "2027-01-01T04:59:00Z"].map((valor) => cuando(valor, ahora).replace(/\s/g, " ")))
      .toEqual(["Hoy, 7:44 p. m.", "4 ene., 11:59 p. m.", "31 dic. 2026, 11:59 p. m."]);
  });

  it("suma el uso por semana del curso", () => {
    const dia = (fecha: string) => ({ dia: fecha, mensajes: 1, practicas: 2, quizzes: 3 });
    // La semana 2 empieza el lunes 11 en Lima, no cuando ya es lunes en UTC.
    const nombres = (momento: string) => usoPorSemana([], new Date(momento)).map(({ nombre }) => nombre);
    expect(["2026-12-24T12:00:00Z", "2027-01-11T04:59:00Z", "2027-01-11T05:00:00Z"].map(nombres)).toEqual([[], ["Semana 1"], ["Semana 1", "Semana 2"]]);
    expect(nombres("2027-03-01T12:00:00Z")).toHaveLength(7);
    const semanas = usoPorSemana([dia("2027-01-03"), dia("2027-01-04"), dia("2027-01-10"), dia("2027-02-18")], new Date("2027-02-19T12:00:00Z"));
    expect(semanas.filter(({ mensajes }) => mensajes).map(({ nombre, mensajes, quizzes }) => [nombre, mensajes, quizzes]))
      .toEqual([["Antes del curso", 1, 3], ["Semana 1", 2, 6], ["Después del curso", 1, 3]]);
  });

  it("escribe lo que contestó cada uno, también si marcó varias", () => {
    expect(respuestasEncuesta(encuesta(1).preguntas, { p1: ["a", "c"], p2: "18" }).map(({ respuesta }) => respuesta)).toEqual(["Sí; A veces", "18"]);
    expect(respuestasEncuesta(null, null)).toEqual([]);
  });

  it("nombra al alumno por su nombre o por su número", () => {
    expect(nombreAlumno({ alumno: 7 }, new Map([[7, "Ana Inventada"]]))).toBe("Ana Inventada");
    expect(nombreAlumno({ alumno: 7 })).toBe("Alumno 07");
    expect(nombreAlumno({ alumno: 123, ensayo: true })).toBe("Alumno 123 (ensayo)");
  });

  it("lee los pasos, los formatos y los conteos, también si llegan raros", () => {
    expect(["principal:0", "comprobacion:2", "cierre:0", "listo", "otro"].map(nombrePaso))
      .toEqual(["en la pregunta, sin ayuda", "en el caso parecido, con la ayuda 2", "en el cierre", "resuelto, sin pasar al siguiente", "otro"]);
    expect(["eleccion", "puntuacion", "sopa", "correccion", "opcion", "tildes"].map(nombreFormato))
      .toEqual(["Elección", "Puntuación", "Sopa de letras", "correccion", "opcion", "tildes"]);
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
    const antes = { causa: "otra", nota: "uno\r\ndos", resuelta: false };
    expect(await marcar(datos({ turno: id(2), antes: "null", causa: "tutor", nota: " Da la\r\nsolución ", resuelta: "1" }))).toEqual({ ok: true });
    expect(await marcar(datos({ turno: id(2), antes: JSON.stringify(antes) }))).toEqual({ ok: true });
    expect(pedidas).toEqual([
      ["centro_marcar", { p_turno: id(2), p_antes: null, p_causa: "tutor", p_nota: "Da la\nsolución", p_resuelta: true }],
      ["centro_marcar", { p_turno: id(2), p_antes: antes, p_causa: null, p_nota: "", p_resuelta: false }],
    ]);
    // Si revalidara, la página volvería a pintarse aunque otro formulario tuviera algo sin guardar.
    expect(revalidar).not.toHaveBeenCalled();
  });

  it("si otra persona cambió la marca, no dice que guardó y devuelve la de ahora", async () => {
    const { marcar } = await import("@/app/desarrollador/acciones");
    for (const actual of [{ causa: "banco", nota: "La suya", resuelta: true }, null]) {
      base.centro_marcar = () => ({ guardada: false, actual });
      expect(await marcar(datos({ turno: id(2), antes: "null", causa: "tutor" }))).toEqual({ ok: false, actual });
    }
    falla.add("centro_marcar");
    expect(await marcar(datos({ turno: id(2), antes: "null", causa: "tutor" }))).toEqual({ ok: false });
    expect(revalidar).not.toHaveBeenCalled();
  });

  it("rechaza lo que no tiene forma válida sin llegar a la base", async () => {
    const { marcar, validarEtiqueta } = await import("@/app/desarrollador/acciones");
    for (const malo of [{ turno: "1" }, { causa: "inventada" }, { nota: "x".repeat(2001) }, { antes: "{" }]) {
      expect(await marcar(datos({ turno: id(2), antes: "null", causa: "otra", nota: "", ...malo }))).toEqual({ ok: false });
    }
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "2" }))).toEqual({ ok: false });
    expect(pedidas).toEqual([]);
  });

  it("confirma un error de la IA y avisa si la base no lo permite", async () => {
    const { validarEtiqueta } = await import("@/app/desarrollador/acciones");
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "1" }))).toEqual({ ok: true });
    expect(revalidar).toHaveBeenCalledWith("/desarrollador");
    expect(pedidas).toEqual([["validar_etiqueta", { p_turno: id(1), p_ok: true }]]);
    falla.add("validar_etiqueta");
    revalidar.mockReset();
    expect(await validarEtiqueta(datos({ turno: id(1), ok: "0" }))).toEqual({ ok: false });
    expect(revalidar).not.toHaveBeenCalled();
  });
});
