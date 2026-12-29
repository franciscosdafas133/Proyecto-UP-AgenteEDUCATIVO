import { createElement as h, Fragment, isValidElement, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AlumnosApoyo } from "@/components/docente/AlumnosApoyo";
import { ComoPidenAyuda, TablaAlumnos } from "@/components/docente/Panel";
import { PanelPractica } from "@/components/docente/PanelPractica";
import { Resumen } from "@/components/docente/Resumen";
import { armarPanel, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import { armarPractica, type FilaEvento } from "@/lib/practica-panel";
import { claveSemana } from "@/lib/resumen-docente";

const ANA = "ana.ejemplo@alum.up.edu.pe";
const LUIS = "luis.ejemplo@alum.up.edu.pe";
const ALUMNOS = [ANA, LUIS];
const ID_ANA = "00000000-0000-4000-8000-00000000000a";
const DOCENTE = "docente-uno", OTRA = "docente-dos", EQUIPO = "persona-del-equipo";
type Seccion = { id: string; nombre: string; docente_id: string; cursos: { nombre: string; fin_semestre: string } };
const seccion = (id: string, nombre: string, docente_id: string, fin_semestre = "2027-02-28"): Seccion =>
  ({ id, nombre, docente_id, cursos: { nombre: "Curso inventado", fin_semestre } });

let secciones: Seccion[];
let sesion: { id: string; rol: string; equipo: boolean };
let ocultos: boolean;
/** Las docentes de demostración. */
let demos: string[];
/** Lo que se pide con la cuenta de quien mira y lo que pide el servidor con su clave. */
let conSesion: string[];
/** Lo último que la docente marcó como trabajado. */
let marca: { id: string; fecha: string } | null;
let conClave: { nombre: string; docente?: string; seccion?: string }[];

vi.mock("next/navigation", () => ({ redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); } }));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: (nombre: string) => ocultos && nombre === "eduka_ocultar_nombres" ? { value: "1" } : undefined }) }));
// Un componente de cliente recibe sus datos en la página aunque no los pinte: se vuelcan todos.
const datos = vi.hoisted(() => (props: unknown) => JSON.stringify(props));
vi.mock("@/components/docente/AvisoSemanal", () => ({ AvisoSemanal: (props: unknown) => `⟦Aviso semanal ${datos(props)}⟧` }));
vi.mock("@/components/docente/ErrorParaClase", () => ({ ErrorParaClase: datos }));
vi.mock("@/components/docente/InterruptorPrueba", () => ({ InterruptorPrueba: (props: unknown) => `⟦Datos de prueba ${datos(props)}⟧` }));
vi.mock("@/components/docente/Refuerzo", () => ({ Refuerzo: (props: unknown) => `⟦Refuerzo ${datos(props)}⟧` }));
const refuerzos = () => {
  const lectura = { select: () => lectura, eq: () => lectura, order: () => lectura, limit: () => lectura, maybeSingle: async () => ({ data: marca, error: null }) };
  return lectura;
};
vi.mock("@/components/docente/SelectorSeccion", async (original) => {
  const { SelectorSeccion } = await original<typeof import("@/components/docente/SelectorSeccion")>();
  return { SelectorSeccion: (props: Parameters<typeof SelectorSeccion>[0]) => h(Fragment, null, datos(props), h(SelectorSeccion, props)) };
});
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: sesion.id } } }) },
    from: (tabla: string) => {
      if (tabla === "refuerzos") {
        conSesion.push(tabla);
        return refuerzos();
      }
      const consulta = {
        select: () => consulta, eq: () => consulta, maybeSingle: async () => ({ data: { rol: sesion.rol, es_demo: demos.includes(sesion.id) }, error: null }),
        order: async () => ({ data: secciones.filter((s) => s.docente_id === sesion.id).map(({ id, nombre }) => ({ id, nombre })), error: null }),
      };
      return consulta;
    },
    rpc: async (nombre: string, { p_seccion }: { p_seccion?: string } = {}) => {
      if (nombre === "es_equipo") return { data: sesion.equipo, error: null };
      conSesion.push(nombre);
      return { data: leer(sesion.id, nombre, p_seccion), error: null };
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    from: (tabla: string) => {
      if (tabla === "perfiles") {
        return { select: () => ({ eq: (_: string, id: string) => ({ maybeSingle: async () => ({ data: { es_demo: demos.includes(id) }, error: null }) }) }) };
      }
      conClave.push({ nombre: tabla });
      if (tabla === "refuerzos") return refuerzos();
      const consulta = Object.assign(Promise.resolve({ data: secciones, error: null, count: 0 }), {
        select: () => consulta, or: () => consulta, order: () => consulta,
      });
      return consulta;
    },
    rpc: (nombre: string, { p_docente, p_que, p_seccion }: { p_docente: string; p_que?: string; p_seccion?: string }) => {
      conClave.push({ nombre: p_que ?? nombre, docente: p_docente, seccion: p_seccion });
      const respuesta = Promise.resolve({ data: leer(p_docente, p_que ?? nombre, p_seccion), error: null });
      return Object.assign(respuesta, { range: () => respuesta });
    },
  }),
}));

const hace = (dias: number, minutos = 0) => new Date(Date.now() - dias * 86_400_000 + minutos * 60_000).toISOString();

const turnos: FilaTurno[] = [ANA, ANA, ANA, LUIS].flatMap((alumno, n) => {
  const comun = { sesion_id: `sesion-${ALUMNOS.indexOf(alumno)}`, alumno, de_demo: false, tipo_error: null, detalle: null, resuelto: null, validado: null, valoracion: null };
  return [
    { ...comun, turno_id: `u${n}`, rol: "user", texto: "¿Cuándo lleva tilde?", paginas: null, politica: null, creado: hace(n === 2 ? 20 : 1, n * 2), valoracion: 1 },
    { ...comun, turno_id: `a${n}`, rol: "assistant", texto: "Respuesta", politica: "explicar_solucion", creado: hace(n === 2 ? 20 : 1, n * 2 + 1),
      paginas: { recuperados: [{ pagina: 12 }], pregunta_id: `u${n}` } },
  ] as FilaTurno[];
});
const item = (elegida: string) => ({ enunciado: "¿Cuál lleva tilde?", opciones: { A: "camión", B: "examen", C: "joven" }, correcta: "A", por_que: "regla", elegida });
const pruebas: FilaPrueba[] = [ANA, LUIS].map((alumno) => ({
  sesion_id: `sesion-${ALUMNOS.indexOf(alumno)}`, alumno, de_demo: false, actualizado: hace(1),
  estado: { tema: "las tildes", fecha: hace(1), indice: 4, aciertos: 1, preguntas: [item("A"), item("B"), item("B"), item("C")] },
}));
const practicas = [0, 1, 2, 3].map((n) => ({
  practica_id: `p${n}`, alumno: ANA, de_demo: false, tema: "acentuacion", terminado: true, fase: "principal", caso: 0, rama: "ultimo_recurso", revelo: true,
  clasificador: null, ms: 900, creado: hace(1, n), accion: "ayuda", nivel: 4, resultado: null, texto: null,
})) as FilaEvento[];

/** La base de mentira: cada docente lee solo sus secciones, por la vía que sea. */
function leer(docente: string, que: string, de?: string): unknown[] {
  const lectura = que.replace(/_docente(_nombres)?$/, "$1");
  if (lectura === "intentos" || lectura === "intentos_seguridad") return [{ dia: "2026-12-24", tipo: "detector", total: 3 }];
  if (docente !== DOCENTE || (de && !secciones.some((s) => s.id === de && s.docente_id === docente))) return [];
  const todo: Record<string, unknown[]> = {
    turnos, pruebas, practicas,
    quiz: [{ tema: "coma", formato: "eleccion", tipo_error: "regla", presentados: 9, respondidos: 7, omitidos: 2, con_descuento: 4, puntos: 11, maximo: 18 }],
    fotos: [{ estado: "corregida", total: 6 }],
    foto_errores: [{ tema: "coma", tipo: "regla", total: 5 }],
    activos_quiz: [{ alumno: ANA }, { alumno: LUIS }],
    sala_nombres: [
      { correo: ANA, alumno: ID_ANA, nombre: "Ana Ejemplo", codigo: "20270001", demo: false },
      { correo: LUIS, alumno: "00000000-0000-4000-8000-00000000000b", nombre: "Luis Ejemplo", codigo: "20270002", demo: false },
    ],
  };
  const clave = { quiz_practico: "quiz" }[lectura] ?? lectura;
  if (!todo[clave]) throw new Error(`lectura sin datos: ${que}`);
  return todo[clave];
}

beforeEach(() => {
  secciones = [seccion("s1", "A", DOCENTE), seccion("s2", "B", OTRA)];
  sesion = { id: EQUIPO, rol: "alumno", equipo: true };
  ocultos = false;
  demos = [];
  conSesion = [];
  marca = null;
  conClave = [];
});

type Parametros = Record<string, string | string[]>;
async function pintar(pagina: "equipo" | "docente", parametros: Parametros) {
  const { default: Pagina } = pagina === "equipo" ? await import("./page") : await import("@/app/docente/page");
  const Dibujo = () => Pagina({ searchParams: Promise.resolve(parametros) }) as unknown as ReactNode;
  const { prelude } = await prerenderToNodeStream(h(Dibujo), { onError: (error) => { throw error; } });
  let html = "";
  for await (const parte of prelude) html += parte;
  return html.replaceAll("&quot;", '"').replaceAll("&amp;", "&");
}
const texto = (html: string) => html.replaceAll("<!-- -->", "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const cuerpo = (html: string) => html.slice(html.indexOf("<main")).replace(/⟦.*?⟧/g, "");

const PESTANAS: Parametros[] = [{}, { vista: "temas" }, { vista: "alumnos" }, { vista: "actividad" }, { alumno: ID_ANA }];
const VISTAS = PESTANAS
  .flatMap((vista) => ["7", "30", "semestre"].map((periodo): Parametros => ({ seccion: "s1", ...vista, periodo })));

describe("la sala docente vista por el equipo", () => {
  it.each(VISTAS)("%j dice lo mismo que la docente ve en /docente", async (parametros) => {
    const equipo = await pintar("equipo", parametros);
    expect(conSesion).toEqual([]);
    sesion = { id: DOCENTE, rol: "docente", equipo: false };
    const docente = await pintar("docente", parametros);
    expect(texto(cuerpo(docente))).toMatch(/\d/);
    expect(texto(docente).includes("|Ana Ejemplo|20270001|")).toBe(parametros.vista !== "temas" && Boolean(parametros.vista || parametros.alumno));
    expect(texto(cuerpo(equipo)).replaceAll("/desarrollador/docente", "/docente")).toBe(texto(cuerpo(docente)));
    // La docente conserva su salida, su lista, su interruptor y su aviso; la ficha del alumno nunca tuvo los dos últimos.
    expect(docente).toMatch(/^<div class="flex h-dvh flex-col [^>]*><header .*<h1 [^>]*>Sala del docente<\/h1>/);
    expect(docente).toContain('aria-label="Vistas"');
    expect(docente).toContain('action="/auth/salir"');
    expect(texto(docente)).toContain("|Salir|");
    expect(docente).toContain('"todas":"Todas mis secciones"');
    expect(docente.includes('⟦Datos de prueba {"activo":')).toBe(!parametros.alumno);
    const conAviso = !parametros.alumno && !parametros.vista;
    expect(docente.includes(`⟦Aviso semanal {"clave":"${claveSemana(new Date())}","saludo":"`)).toBe(conAviso);
    expect(docente.includes('"puntos":[{"titulo":')).toBe(conAviso);
  });

  it.each(VISTAS)("%j es solo para mirar, sus enlaces se quedan aquí y no lleva correos ni a la docente", async (parametros) => {
    const html = await pintar("equipo", parametros);
    expect(html).toContain("Así lo ve la docente de esta sección.");
    expect(html).toContain("Los nombres son los que EDÜKA le muestra a ella");
    expect(html).not.toMatch(/Datos de prueba|Aviso semanal|auth\/salir|@|docente-uno|docente-dos/);
    // El marco de /desarrollador ya trae cabecera, título y alto.
    expect(html).not.toMatch(/<header|<h1|h-dvh/);
    expect(html).toContain('aria-label="Vistas de la sala"');
    const enlaces = [...html.matchAll(/(?:href|action)="([^"#]*)/g)].map(([, ruta]) => ruta);
    expect(enlaces.length).toBeGreaterThan(4);
    for (const ruta of enlaces) expect(ruta).toMatch(/^\/desarrollador\/docente(\?|$)/);
    expect(enlaces.join()).not.toMatch(/Ejemplo|2027000/);
    for (const ruta of enlaces.filter((r) => r.includes("?"))) expect(ruta).toContain("seccion=s1");
  });

  it("el equipo ve lo que la docente marcó, sin el botón para marcar ni deshacer", async () => {
    marca = { id: "r1", fecha: "2027-01-06" };
    const html = await pintar("equipo", { seccion: "s1" });
    expect(texto(html)).toContain("|Trabajado el 6 de enero|");
    expect(html).not.toMatch(/⟦Refuerzo|Marcar como trabajado|Deshacer|r1/);
    expect(conSesion).toEqual([]);
    expect(conClave).toContainEqual({ nombre: "refuerzos" });
  });

  it.each(VISTAS)("%j con los nombres ocultos lo dice y no lee la sala", async (parametros) => {
    ocultos = true;
    const html = await pintar("equipo", parametros);
    expect(texto(html)).toBe("|Esta página muestra nombres y códigos. Pulsa «Mostrar nombres» para verla.|");
    expect(conClave).toEqual([]);
  });

  it.each(["equipo", "docente"] as const)("a una docente de demostración no se le piden los intentos bloqueados, que son de alumnos reales (%s)", async (pagina) => {
    if (pagina === "docente") sesion = { id: DOCENTE, rol: "docente", equipo: false };
    const pedidos = () => [...conSesion, ...conClave.map(({ nombre }) => nombre)].filter((nombre) => nombre.startsWith("intentos"));
    const actividad = { seccion: "s1", vista: "actividad" };
    demos = [DOCENTE];
    expect(await pintar(pagina, actividad)).not.toContain("Intentos bloqueados");
    expect(pedidos()).toEqual([]);
    demos = [OTRA];
    expect(await pintar(pagina, actividad)).toContain("Intentos bloqueados esta semana: 3");
    expect(pedidos()).toHaveLength(1);
  });

  it("la docente sale de la sección, no de la dirección ni de quien mira", async () => {
    sesion = { id: OTRA, rol: "docente", equipo: true };
    await pintar("equipo", { seccion: "s1", vista: "actividad", docente: OTRA, p_docente: OTRA, usuario: OTRA });
    const lecturas = conClave.filter(({ nombre }) => nombre !== "secciones");
    expect(new Set(lecturas.map(({ docente }) => docente))).toEqual(new Set([DOCENTE]));
    expect(new Set(lecturas.map(({ nombre }) => nombre))).toEqual(new Set([
      "turnos", "pruebas", "practicas", "quiz", "fotos", "foto_errores", "activos_quiz", "intentos", "sala_docente_nombres",
    ]));
    for (const { nombre, seccion: de } of lecturas) expect(de).toBe(nombre === "intentos" ? undefined : "s1");
  });

  it.each([["una docente", { id: DOCENTE, rol: "docente", equipo: false }], ["un alumno", { id: "alumno", rol: "alumno", equipo: false }]])(
    "%s vuelve al inicio sin que se use la clave del servidor", async (_, quien) => {
      sesion = quien;
      const { default: Pagina } = await import("./page");
      await expect(Pagina({ searchParams: Promise.resolve({ seccion: "s1" }) })).rejects.toThrow("redirect /");
      expect(conClave).toEqual([]);
    });

  it.each<[string, Parametros, string]>([
    ["una sección que no existe", { seccion: "inventada" }, "La sección solicitada no está disponible."],
    ["dos secciones a la vez", { seccion: ["s1", "s2"] }, "La sección solicitada no está disponible."],
    ["ninguna sección", { vista: "alumnos" }, "Elige una sección para ver lo que ve su docente."],
  ])("con %s avisa y no lee nada de nadie", async (_, parametros, aviso) => {
    const html = await pintar("equipo", parametros);
    expect(html).toContain(aviso);
    expect(html).not.toContain("Así lo ve la docente");
    expect(conClave).toEqual([{ nombre: "secciones" }]);
  });

  it("lista todas las secciones y distingue las que se llaman igual", async () => {
    secciones = [seccion("s1", "A", DOCENTE), seccion("s2", "A", OTRA), seccion("s3", "B", OTRA)];
    const html = await pintar("equipo", {});
    const opciones = [...html.matchAll(/<option[^>]*>([^<]*)/g)].map(([, nombre]) => nombre);
    expect(opciones).toEqual(["Elige una sección", "A · Curso inventado · docente 2", "A · Curso inventado · docente 1", "B"]);
  });

  it("si el curso y la docente también son los mismos, dice cuándo termina cada uno", async () => {
    secciones = [seccion("s1", "A", DOCENTE), seccion("s2", "A", DOCENTE, "2027-07-15"), seccion("s3", "A", OTRA)];
    const html = await pintar("equipo", {});
    const opciones = [...html.matchAll(/<option[^>]*>([^<]*)/g)].map(([, nombre]) => nombre);
    expect(opciones).toEqual(["Elige una sección", "A · Curso inventado · docente 2 · termina el 28/02/2027",
      "A · Curso inventado · docente 2 · termina el 15/07/2027", "A · Curso inventado · docente 1"]);
  });
});

// Next manda al navegador la «key» de cada fila, aunque no se vea en las etiquetas.
it("ninguna clave de las listas lleva el correo", () => {
  const panel = armarPanel(turnos, pruebas, { incluirDemo: true, ventanaDias: 30 });
  const practica = armarPractica(practicas, { incluirDemo: true });
  const enlaceAlumno = (codigo: string) => codigo;
  const directorio = {};
  const listas = [
    Resumen({ datos: panel, enlace: (vista) => vista, refuerzo: null }),
    AlumnosApoyo({ datos: panel, practica, directorio, enlaceAlumno }),
    TablaAlumnos({ datos: panel, directorio, enlaceAlumno }),
    ComoPidenAyuda({ datos: panel, directorio, enlaceAlumno }),
    PanelPractica({ datos: practica, nota: "", directorio, enlaceAlumno }),
  ];
  const claves = (nodo: ReactNode): (string | null)[] => Array.isArray(nodo) ? nodo.flatMap(claves)
    : isValidElement<{ children?: ReactNode }>(nodo) ? [nodo.key, ...claves(nodo.props.children)] : [];
  const todas = listas.flatMap(claves).filter((clave) => clave !== null);
  expect(JSON.stringify(panel)).toContain(ANA);
  expect(todas).toContain("apoyo-0");
  expect(todas.filter((clave) => clave.includes("@"))).toEqual([]);
});
