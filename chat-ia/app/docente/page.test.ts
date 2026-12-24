import { createElement as h, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { armarFicha } from "@/lib/ficha-alumno";
import { fichaSinTexto, panelSinTexto } from "@/lib/leer-sala";
import { armarPanel, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import type { FilaEvento } from "@/lib/practica-panel";

// Todo lo que escribe un alumno inventado lleva esta marca: no puede salir de aquí hacia el navegador.
const MARCA = "ZZALUMNO";
const ANA = "ana.ejemplo@alum.up.edu.pe";
const LUIS = "luis.ejemplo@alum.up.edu.pe";
const hace = (dias: number, minutos = 0) => new Date(Date.now() - dias * 86_400_000 + minutos * 60_000).toISOString();

let turnos: FilaTurno[];
let pruebas: FilaPrueba[];
let eventos: FilaEvento[];
let rol: string;
/** Lo que se pide con la cuenta de la docente, que ella podría repetir por su cuenta. */
let pedidas: string[];

vi.mock("next/navigation", () => ({ redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); } }));
// Un componente de cliente recibe sus datos en la página aunque no los pinte: se vuelcan todos.
const volcar = vi.hoisted(() => (props: unknown) => JSON.stringify(props));
vi.mock("@/components/docente/AvisoSemanal", () => ({ AvisoSemanal: volcar }));
vi.mock("@/components/docente/ErrorParaClase", () => ({ ErrorParaClase: volcar }));
vi.mock("@/components/docente/InterruptorPrueba", () => ({ InterruptorPrueba: volcar }));
vi.mock("@/components/docente/SelectorSeccion", () => ({ SelectorSeccion: volcar }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    auth: { getUser: async () => ({ data: { user: { id: "docente-1" } } }) },
    from: () => {
      const consulta = {
        select: () => consulta, eq: () => consulta, maybeSingle: async () => ({ data: { rol } }),
        order: async () => ({ data: [{ id: "s1", nombre: "A" }], error: null }),
      };
      return consulta;
    },
    rpc: async (nombre: string) => {
      pedidas.push(nombre);
      return { data: nombre === "alias_de_alumnos" ? [
        { correo: ANA, nombre: "Ana", apellido: "Ejemplo", codigo: "000111111" },
        { correo: LUIS, nombre: "Luis", apellido: "Ejemplo", codigo: "000222222" },
      ] : [], error: null };
    },
  }),
}));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    rpc: (_: string, { p_que }: { p_que: "turnos" | "pruebas" | "practicas" }) => ({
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

const texto = (html: string) => html.replace(/<!--.*?-->/g, "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");

describe("sala docente", () => {
  it.each<Record<string, string>>([{}, { vista: "temas" }, { vista: "alumnos" }, { vista: "actividad" }, { alumno: "000111111" }, { vista: "conversaciones" }])(
    "la página %j no lleva nada escrito por un alumno ni enlaces a conversaciones", async (parametros) => {
      const html = await pintar(parametros);
      expect(html).toContain("Sala del docente");
      expect(html).not.toContain("Cargando…");
      expect(html).not.toContain(MARCA);
      expect(html).not.toMatch(/vista=conversaciones|sesion=/);
      expect(pedidas.filter((nombre) => /^(turnos|pruebas|practicas|conversaciones|hilo)_docente$/.test(nombre))).toEqual([]);
    });

  it("la ficha conserva sus números, los temas de las preguntas y qué opción marcó", async () => {
    const html = await pintar({ alumno: "000111111" });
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
