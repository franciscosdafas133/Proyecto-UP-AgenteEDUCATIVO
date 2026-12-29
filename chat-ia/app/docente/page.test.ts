import { createElement as h, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Alias } from "@/lib/alias";
import { armarFicha } from "@/lib/ficha-alumno";
import { fichaSinTexto, panelSinTexto } from "@/lib/leer-sala";
import { armarPanel, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import type { FilaEvento } from "@/lib/practica-panel";

// Todo lo que escribe un alumno inventado lleva esta marca: no puede salir de aquí hacia el navegador.
const MARCA = "ZZALUMNO";
const ANA = "ana.ejemplo@alum.up.edu.pe";
const LUIS = "luis.ejemplo@alum.up.edu.pe";
const ID_ANA = "00000000-0000-4000-8000-00000000000a";
const ID_LUIS = "00000000-0000-4000-8000-00000000000b";
const hace = (dias: number, minutos = 0) => new Date(Date.now() - dias * 86_400_000 + minutos * 60_000).toISOString();

let turnos: FilaTurno[];
let pruebas: FilaPrueba[];
let eventos: FilaEvento[];
let rol: string;
let nombres: Alias[];
let falloNombres: { code: string } | null;
/** Lo que se pide con la cuenta de la docente, que ella podría repetir por su cuenta. */
let pedidas: string[];
let misSecciones: { id: string; nombre: string }[];
/** Lo que responde la base al pedir la última marca, y con qué se pidió. */
let marca: { data: { id: string; fecha: string } | null; error: { code: string } | null };
let filtros: unknown[][];
let datosPrueba: boolean | null;

vi.mock("next/navigation", () => ({ redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); } }));
// Un componente de cliente recibe sus datos en la página aunque no los pinte: se vuelcan todos.
const volcar = vi.hoisted(() => (props: unknown) => JSON.stringify(props));
vi.mock("@/components/docente/AvisoSemanal", () => ({ AvisoSemanal: volcar }));
vi.mock("@/components/docente/ErrorParaClase", () => ({ ErrorParaClase: volcar }));
vi.mock("@/components/docente/InterruptorPrueba", () => ({ InterruptorPrueba: volcar }));
vi.mock("@/components/docente/Refuerzo", () => ({ Refuerzo: (props: unknown) => `⟦Refuerzo ${volcar(props)}⟧` }));
vi.mock("@/components/docente/SelectorSeccion", () => ({ SelectorSeccion: volcar }));
vi.mock("@/lib/datos-prueba-estado", () => ({ datosPruebaActivos: async () => datosPrueba }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "docente-1" } } }) },
    from: (tabla: string) => {
      if (tabla === "refuerzos") {
        const lectura = {
          select: () => lectura, order: () => lectura, limit: () => lectura, maybeSingle: async () => marca,
          eq: (...filtro: unknown[]) => { filtros.push(filtro); return lectura; },
        };
        return lectura;
      }
      const consulta = {
        select: () => consulta, eq: () => consulta, maybeSingle: async () => ({ data: { rol } }),
        order: async () => ({ data: misSecciones, error: null }),
      };
      return consulta;
    },
    rpc: async (nombre: string) => {
      pedidas.push(nombre);
      return { data: [], error: null };
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    rpc: (nombre: string, { p_que, p_docente }: { p_que: "turnos" | "pruebas" | "practicas"; p_docente: string }) => nombre === "sala_docente_nombres" ? Promise.resolve(
      falloNombres ? { data: null, error: falloNombres } : { data: p_docente === "docente-1" ? nombres : [], error: null },
    ) : ({
      range: async () => ({ data: { turnos, pruebas, practicas: eventos }[p_que], error: null }),
    }),
  }),
}));

function pregunta(n: number, alumno: string, datos: Partial<FilaTurno> & { pagina?: number } = {}): FilaTurno[] {
  const { pagina, ...resto } = datos;
  const comun = { sesion_id: `s-${alumno}`, alumno, de_demo: false, tipo_error: null, detalle: null, resuelto: null, validado: null, valoracion: null };
  return [
    { ...comun, turno_id: `u${n}`, rol: "user", texto: `¿Cuándo lleva tilde ${MARCA} ${n}?`, paginas: null, politica: null, creado: hace(1, n * 2), ...resto },
    { ...comun, turno_id: `a${n}`, rol: "assistant", texto: `Respuesta que cita ${MARCA}`, politica: "respuesta_directa", creado: hace(1, n * 2 + 1),
      paginas: { recuperados: pagina ? [{ pagina }] : [], pregunta_id: `u${n}` } },
  ];
}

beforeEach(() => {
  rol = "docente";
  pedidas = [];
  misSecciones = [{ id: "s1", nombre: "A" }];
  marca = { data: null, error: null };
  filtros = [];
  datosPrueba = false;
  falloNombres = null;
  nombres = [
    { correo: ANA, alumno: ID_ANA, nombre: "Ana Ejemplo", codigo: "20270001", demo: false },
    { correo: LUIS, alumno: ID_LUIS, nombre: "Luis Ejemplo", codigo: "20270002", demo: false },
  ];
  turnos = [
    ...pregunta(1, ANA, { pagina: 12, valoracion: -1, tipo_error: "Acentuación", detalle: `escribió ${MARCA}`, validado: true }),
    ...pregunta(2, ANA, { pagina: 12, tipo_error: "Acentuación", detalle: `escribió ${MARCA}`, validado: false }),
    ...pregunta(3, ANA, { valoracion: 1, tipo_error: "Puntuación", detalle: `escribió ${MARCA}` }),
    ...pregunta(4, LUIS, { pagina: 80 }),
  ];
  const item = (elegida: string) => ({ enunciado: "¿Cuál lleva tilde?", opciones: { A: "camión", B: "examen", C: "joven" }, correcta: "A", por_que: "regla", elegida });
  pruebas = [ANA, LUIS].map((alumno, i) => ({
    sesion_id: `s-${alumno}`, alumno, de_demo: false, actualizado: hace(1),
    estado: { tema: i ? `las tildes ${MARCA}` : `algo raro ${MARCA}`, fecha: hace(1), indice: 2, aciertos: 1, preguntas: [item("A"), item("B")] },
  }));
  const evento = { practica_id: "p1", alumno: ANA, de_demo: false, tema: "acentuacion", terminado: true, fase: "principal", caso: 0, rama: null, revelo: false, clasificador: null, ms: 900 };
  eventos = [
    { ...evento, creado: hace(1), accion: "iniciar", nivel: 0, resultado: null, texto: null },
    { ...evento, creado: hace(1, 1), accion: "responder", nivel: 1, resultado: "incorrecto", texto: `Creo que ${MARCA}` },
  ];
});

async function pintar(parametros: Record<string, string>) {
  const { default: Docente } = await import("./page");
  // El dibujo espera a los componentes asíncronos, también a los que van dentro de Suspense.
  const Pagina = () => Docente({ searchParams: Promise.resolve(parametros) }) as unknown as ReactNode;
  const { prelude } = await prerenderToNodeStream(h(Pagina), { onError: (error) => { throw error; } });
  let html = "";
  for await (const parte of prelude) html += parte;
  return html;
}

const texto = (html: string) => html.replaceAll("<!-- -->", "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");

describe("sala docente", () => {
  it.each<Record<string, string>>([{}, { vista: "temas" }, { vista: "alumnos" }, { vista: "actividad" }, { alumno: ID_ANA }, { vista: "conversaciones" }])(
    "la página %j no lleva nada escrito por un alumno ni enlaces a conversaciones", async (parametros) => {
      const html = await pintar(parametros);
      expect(html).toContain("Sala del docente");
      expect(html).not.toContain("Cargando…");
      expect(html).not.toContain(MARCA);
      expect(html).not.toMatch(/vista=conversaciones|sesion=/);
      expect(pedidas.filter((nombre) => /^(turnos|pruebas|practicas|conversaciones|hilo)_docente$/.test(nombre))).toEqual([]);
    });

  it("la ficha conserva sus números, los temas de las preguntas y qué opción marcó", async () => {
    const html = await pintar({ alumno: ID_ANA });
    const ficha = texto(html);
    expect(ficha).toContain("|3|Preguntas al tutor|");
    expect(ficha).toContain("|50 %|Acierto en prácticas|");
    expect(ficha).toContain("|1 de 1|Práctica paso a paso|");
    expect(ficha).toContain("Eligió «B) examen»; la correcta era «A) camión»");
    expect(ficha.split("Temas de sus preguntas recientes")[1]).toContain("Acentuación");
    expect(html).toMatch(/overflow-x-auto"><table/);
  });

  it.each(["temas", "alumnos"])("la tabla de %s se desplaza dentro de su tarjeta", async (vista) => {
    expect(await pintar({ vista })).toMatch(/overflow-x-auto"><table/);
  });

  // Las otras pestañas, con quien pide ayuda, se miran en app/desarrollador/docente/page.test.ts.
  it.each<Record<string, string>>([{ vista: "alumnos" }, { alumno: ID_ANA }])("%j muestra el nombre y el código de la lista, y sus enlaces no los llevan", async (parametros) => {
    const html = await pintar(parametros);
    expect(texto(html)).toContain("|Ana Ejemplo|20270001|");
    expect(html).not.toContain("@");
    for (const [, ruta] of html.matchAll(/href="([^"]*)/g)) expect(decodeURIComponent(ruta)).not.toMatch(/Ana|2027000|@/);
    if (!parametros.alumno) expect(html).toContain(`alumno=${ID_ANA}`);
  });

  it("sin nombre sale el correo, y sin código no sale ninguno", async () => {
    nombres = [{ ...nombres[0], nombre: null, codigo: null }, { ...nombres[1], codigo: null, demo: true }];
    const html = texto(await pintar({ vista: "alumnos" }));
    expect(html).toContain(`|${ANA}|`);
    expect(html).not.toContain(`|${ANA}|${ANA}|`);
    expect(html).toContain("|Luis Ejemplo |demo|1|");
  });

  it("dos alumnos que se llaman igual se distinguen por el código o, si falta, por el correo", async () => {
    nombres = [{ ...nombres[0], nombre: "José Núñez" }, { ...nombres[1], nombre: "JOSÉ NÚÑEZ", codigo: null }];
    const html = texto(await pintar({ vista: "alumnos" }));
    expect(html).toContain("|José Núñez|20270001|");
    expect(html).toContain(`|JOSÉ NÚÑEZ|${LUIS}|`);
  });

  it("si no se pueden leer los nombres, abre con los correos y el registro no lleva a nadie", async () => {
    falloNombres = { code: "PGRST202" };
    const registro = vi.spyOn(console, "error").mockImplementation(() => {});
    const html = await pintar({ vista: "alumnos" });
    expect(texto(html)).toContain(`|${ANA}|`);
    expect(html).toContain("No se pudieron cargar los nombres");
    expect(html).not.toContain("alumno=");
    expect(registro.mock.calls).toContainEqual(["nombres alumnos", "PGRST202"]);
    expect(JSON.stringify(registro.mock.calls)).not.toMatch(/@|Ejemplo|2027000/);
    registro.mockRestore();
  });

  it("la portada no lleva nombres, códigos, correos ni cuentas de alumnos; la tarjeta de apoyo va arriba en Alumnos", async () => {
    const [primera] = (pruebas[0].estado as { preguntas: { elegida: string }[] }).preguntas;
    pruebas = pruebas.map((fila) => ({ ...fila, estado: { ...(fila.estado as object), indice: 4, aciertos: 0, preguntas: [1, 2, 3, 4].map(() => ({ ...primera, elegida: "B" })) } }));
    for (const conNombres of [true, false]) {
      if (!conNombres) falloNombres = { code: "PGRST202" };
      const registro = vi.spyOn(console, "error").mockImplementation(() => {});
      const portada = await pintar({});
      expect(portada).toContain("Temas más difíciles");
      expect(portada).not.toMatch(/Ejemplo|2027000|@|alum\.up|00000000-0000|necesitan apoyo/);
      const alumnos = texto(await pintar({ vista: "alumnos" }));
      const [antes, despues] = alumnos.split("|Alumnos que necesitan apoyo|");
      expect(antes).not.toContain("|Último uso|");
      expect(despues.split("|Último uso|")[0]).toContain(conNombres ? "Ana Ejemplo|20270001|" : `${ANA}|`);
      registro.mockRestore();
    }
  });

  const refuerzo = (html: string) => JSON.parse(html.match(/⟦Refuerzo (.*?)⟧/)![1].replaceAll("&quot;", '"'));

  it("con una sola sección, el botón recibe esa y lo último que se marcó en el tema de la portada", async () => {
    marca.data = { id: "r1", fecha: "2027-01-06" };
    const datos = refuerzo(await pintar({}));
    expect(datos).toEqual({ seccion: "s1", tema: "acentuacion", marca: { id: "r1", dia: "6 de enero", deHoy: false }, datosPrueba: false });
    expect(filtros).toEqual([["seccion_id", "s1"], ["tema", "acentuacion"]]);
  });

  it("«hoy» es el día de Lima: a las 9 p. m. el servidor ya está en mañana", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2027-01-07T02:00:00Z") });
    try {
      turnos = turnos.map((fila) => ({ ...fila, creado: "2027-01-06T15:00:00Z" }));
      marca.data = { id: "r1", fecha: "2027-01-06" };
      expect(refuerzo(await pintar({})).marca.deHoy).toBe(true);
    } finally {
      vi.useRealTimers();
    }
  });

  // Si no se sabe, el interruptor se ve apagado y es la acción la que no guarda.
  it.each([[true, true], [false, false], [null, false]])("con los datos de prueba en %s, el interruptor y la tarjeta reciben %s", async (activos, visto) => {
    datosPrueba = activos;
    const html = await pintar({});
    expect(html.replaceAll("&quot;", '"')).toContain(`{"activo":${visto}}`);
    expect(refuerzo(html).datosPrueba).toBe(visto);
  });

  it("con varias secciones hay que elegir una", async () => {
    misSecciones = [{ id: "s1", nombre: "A" }, { id: "s2", nombre: "B" }];
    expect(refuerzo(await pintar({}))).toEqual({ tema: "acentuacion", marca: null, datosPrueba: false });
    expect(filtros).toEqual([]);
    expect(refuerzo(await pintar({ seccion: "s2" })).seccion).toBe("s2");
  });

  it("si la tabla aún no existe, la portada se ve igual", async () => {
    const antes = await pintar({});
    marca = { data: null, error: { code: "PGRST205" } };
    const registro = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(await pintar({})).toBe(antes);
    expect(registro).toHaveBeenCalledWith("docente refuerzos", "PGRST205");
    registro.mockRestore();
  });

  it.each(["000111111", "20270001", ANA, "Ana Ejemplo"])("la ficha no abre con «%s»", async (alumno) => {
    expect(await pintar({ alumno })).not.toContain("Ficha del alumno");
  });

  it("un alumno que no es de sus secciones no abre ficha", async () => {
    expect(await pintar({ alumno: "00000000-0000-4000-8000-0000000000ff" })).toContain("No encontramos a ese alumno en esta sección.");
  });

  it("quien no es docente no entra", async () => {
    rol = "alumno";
    const { default: Docente } = await import("./page");
    await expect(Docente({ searchParams: Promise.resolve({}) })).rejects.toThrow("redirect /");
  });
});

describe("quitar el texto", () => {
  /** Todo lo que no es texto, en orden. */
  const numeros = (dato: unknown): unknown[] => typeof dato === "number" || typeof dato === "boolean" || dato === null ? [dato]
    : dato && typeof dato === "object" ? Object.values(dato).flatMap(numeros) : [];

  it("deja iguales todos los números del grupo y de la ficha", () => {
    const panel = armarPanel(turnos, pruebas, { incluirDemo: true, ventanaDias: 7 });
    const ficha = armarFicha(turnos, pruebas, ANA, { incluirDemo: true });
    // La prueba solo vale si el original sí traía el texto.
    for (const original of [panel, ficha]) expect(JSON.stringify(original)).toContain(MARCA);
    for (const limpio of [panelSinTexto(panel), fichaSinTexto(ficha)]) expect(JSON.stringify(limpio)).not.toContain(MARCA);
    expect(panel.resumen).toMatchObject({ preguntas: 4 });
    expect(numeros(panelSinTexto(panel))).toEqual(numeros(panel));
    expect(numeros(fichaSinTexto(ficha))).toEqual(numeros(ficha));
  });
});
