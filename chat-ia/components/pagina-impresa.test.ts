// @vitest-environment jsdom

import { act, cloneElement, createElement as h, isValidElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Pruebas from "@/app/pruebas/page";
import Repaso from "@/app/repaso/page";
import { Hilo, PorCorregir } from "@/components/desarrollador/Vistas";
import { Alumno as AlumnoDiagnostico } from "@/components/diagnostico/Vistas";
import { TemasYErrores } from "@/components/docente/Panel";
import { Resumen } from "@/components/docente/Resumen";
import FotoManuscrita from "@/components/FotoManuscrita";
import MessageBubble from "@/components/MessageBubble";
import Practica from "@/components/Practica";
import ResultadoPregunta from "@/components/ResultadoPregunta";
import { corregir, type FormaPrueba, type Intento } from "@/lib/diagnostico";
import { armarPanel, type FilaPrueba, type FilaTurno } from "@/lib/panel";
import type { Vista } from "@/lib/practica";
import type { Simulado, TurnoSimulado } from "@/lib/probador";
import type { ItemQuiz, ResultadoQuiz } from "@/lib/quiz-practico";
import type { DatosRepaso } from "@/lib/repaso";
import { TEMAS, temaPorId } from "@/lib/temas";

const mocksRepaso = vi.hoisted(() => ({
  datos: null as DatosRepaso | null,
}));
const mocksPruebas = vi.hoisted(() => ({
  simulados: [] as Simulado[],
  turnos: [] as TurnoSimulado[],
}));

vi.mock("@/lib/preparar-foto", () => ({
  TIPOS_FOTO: "image/jpeg",
  prepararFoto: async (archivo: File) => archivo,
}));

vi.mock("@/components/desarrollador/Marcar", () => ({ Marcar: () => null }));
vi.mock("@/components/desarrollador/Revisar", () => ({ Revisar: () => null }));
vi.mock("@/components/diagnostico/Decidir", () => ({ Decidir: () => null }));
vi.mock("@/components/Sugerencia", () => ({ BotonSugerencia: () => null }));
vi.mock("next/headers", () => ({ cookies: async () => ({ getAll: () => [] }) }));
vi.mock("next/navigation", () => ({ redirect: (a: string) => { throw new Error(`redirige a ${a}`); } }));
vi.mock("@/lib/probador-servidor", () => ({
  accesoPruebas: async () => "probador",
  leerSimulados: async () => mocksPruebas.simulados,
  leerHiloSimulado: async () => mocksPruebas.turnos,
}));
vi.mock("@/lib/perfil", () => ({
  obtenerPerfil: async () => ({ user: { id: "u1" }, perfil: { rol: "alumno", aviso_version: 99 } }),
}));
vi.mock("@/lib/aviso", () => ({ avisoVigente: () => true }));
vi.mock("@/lib/supabase/server", () => ({ createClient: async () => ({}) }));
vi.mock("@/lib/repaso", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/repaso")>();
  return { ...actual, cargarRepaso: async () => mocksRepaso.datos! };
});

let contenedor: HTMLDivElement;
let raiz: Root;

async function resolverServidor(nodo: ReactNode): Promise<ReactNode> {
  if (Array.isArray(nodo)) return Promise.all(nodo.map(resolverServidor));
  if (!isValidElement(nodo)) return nodo;
  if (typeof nodo.type === "function" && nodo.type.constructor.name === "AsyncFunction") {
    return resolverServidor(await (nodo.type as (p: unknown) => Promise<ReactNode>)(nodo.props));
  }
  const props = nodo.props as { children?: ReactNode };
  return props.children === undefined ? nodo : cloneElement(nodo, undefined, await resolverServidor(props.children));
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  contenedor = document.createElement("div");
  document.body.append(contenedor);
  raiz = createRoot(contenedor);
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  contenedor.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("página impresa en todas las pantallas (sin doble conversión)", () => {
  it("chat (MessageBubble): convierte respuestas de EDÜKA al pintar y copiar, nunca al alumno", async () => {
    const escribir = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText: escribir }, configurable: true });

    const contenido =
      "El párrafo analizante (p. 7) y la tilde diacrítica (p. 14) están en pp. 12–19. "
      + "Escribiste «página 14» y citaste (Vargas Llosa, 2010, p. 45).\n\nFuente: material del curso (p. 7, p. 14).";

    await act(async () => raiz.render(h(MessageBubble, {
      message: { id: "a1", role: "assistant", content: contenido, createdAt: 1 },
    })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("(p. 3)");
    expect(texto).toContain("(p. 10)");
    expect(texto).toContain("pp. 8–15");
    expect(texto).toContain("«página 14»");
    expect(texto).toContain("(Vargas Llosa, 2010, p. 45)");
    expect(texto).not.toContain("(p. 7)");
    expect(texto).not.toContain("(p. 14)");
    expect(texto).not.toContain("pp. 12–19");
    // Sin doble conversión (14 → 10, nunca 6).
    expect(texto).not.toContain("(p. 6)");

    const copiar = contenedor.querySelector<HTMLButtonElement>('button[aria-label="Copiar respuesta"]')!;
    await act(async () => copiar.click());
    expect(escribir).toHaveBeenCalledWith(
      "El párrafo analizante (p. 3) y la tilde diacrítica (p. 10) están en pp. 8–15. "
      + "Escribiste «página 14» y citaste (Vargas Llosa, 2010, p. 45).",
    );

    // Mensaje del alumno intacto.
    await act(async () => raiz.render(h(MessageBubble, {
      message: { id: "u1", role: "user", content: "No entiendo la p. 14 ni la página 11", createdAt: 2 },
    })));
    expect(contenedor.textContent).toContain("No entiendo la p. 14 ni la página 11");

    // Streaming: la cita incompleta al final espera antes de mostrarse y aparece ya convertida al cerrarse.
    await act(async () => raiz.render(h(MessageBubble, {
      message: { id: "s1", role: "assistant", content: "La regla está en (p. 14", createdAt: 3 },
      streaming: true,
    })));
    const streamTexto = contenedor.querySelector(".prose-chat")?.textContent ?? "";
    expect(streamTexto).toBe("La regla está en (");
    expect(streamTexto).not.toContain("14");
    expect(streamTexto).not.toContain("10");

    await act(async () => raiz.render(h(MessageBubble, {
      message: { id: "s1", role: "assistant", content: "La regla está en (p. 14).", createdAt: 3 },
      streaming: true,
    })));
    expect(contenedor.querySelector(".prose-chat")?.textContent ?? "").toBe("La regla está en (p. 10).");
  });

  it("práctica paso a paso (Practica): muestra la página impresa en la cita, la ayuda y los mensajes", async () => {
    const vista: Vista = {
      fase: "principal",
      tema: "Acentuación",
      caso: 1,
      total: 3,
      pregunta: "¿Lleva tilde «más»?",
      nivel: 4,
      niveles: [1, 2, 3, 4],
      ayuda: { nivel: 4, tipo: "respuesta", texto: "«Más» de cantidad lleva tilde (p. 14).", pagina: 14 },
      cita: { texto: "El párrafo analizante abre con la oración temática.", pagina: 7 },
      mensajes: [{ tipo: "sigue", texto: "Revisa el segundo párrafo de la página 135." }],
      ideas: [{ texto: "Lo leí en la página 135.", estado: "construida" }],
      acciones: ["responder", "saltar"],
    };
    const fetch = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: null }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: "p1", version: 1, vista }), { status: 200 }));
    vi.stubGlobal("fetch", fetch);

    await act(async () => raiz.render(h(Practica, {
      tema: TEMAS[1],
      onSalir: vi.fn(),
      onOtro: vi.fn(),
      onQuiz: vi.fn(),
    })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("Material del curso, p. 3");
    expect(texto).toContain("La respuesta, p. 10");
    expect(texto).toContain("«Más» de cantidad lleva tilde (p. 10).");
    expect(texto).toContain("Revisa el segundo párrafo de la página 131.");
    expect(texto).toContain("Lo leí en la página 135.");
    expect(texto).not.toContain("p. 7");
    expect(texto).not.toContain("p. 14");
    expect(texto).not.toContain("p. 6");
    expect(texto).not.toContain("segundo párrafo de la página 135");

    // Pista (como en lecturas.json) y lista «Para repasar» también convierten páginas.
    const vistaPista: Vista = {
      ...vista,
      nivel: 2,
      ayuda: { nivel: 2, tipo: "pista", texto: "Revisa el quinto párrafo de la página 137." },
      mensajes: [],
      cita: null,
    };
    const fetchPista = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: null }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: "p2", version: 1, vista: vistaPista }), { status: 200 }));
    vi.stubGlobal("fetch", fetchPista);
    await act(async () => raiz.unmount());
    raiz = createRoot(contenedor);
    await act(async () => raiz.render(h(Practica, {
      tema: TEMAS[1],
      onSalir: vi.fn(),
      onOtro: vi.fn(),
      onQuiz: vi.fn(),
    })));
    expect(contenedor.textContent).toContain("quinto párrafo de la página 133.");
    expect(contenedor.textContent).not.toContain("página 137");

    // Frase por completar, y «Para repasar» al terminar.
    const pintar = async (v: Vista) => {
      vi.stubGlobal("fetch", vi.fn()
        .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: null }), { status: 200 }))
        .mockResolvedValueOnce(new Response(JSON.stringify({ practicaId: "p3", version: 1, vista: v }), { status: 200 })));
      await act(async () => raiz.unmount());
      raiz = createRoot(contenedor);
      await act(async () => raiz.render(h(Practica, { tema: TEMAS[1], onSalir: vi.fn(), onOtro: vi.fn(), onQuiz: vi.fn() })));
      return contenedor.textContent ?? "";
    };
    const hueco = await pintar({ ...vistaPista, nivel: 3, ayuda: { nivel: 3, tipo: "hueco", texto: "Según la página 137, la idea es ___." } });
    expect(hueco).toContain("Completa la frase: Según la página 133, la idea es ___.");
    const fin = await pintar({ ...vistaPista, fase: "fin", ayuda: null, repasar: [{ texto: "Relee la página 138.", estado: "construida" }] });
    expect(fin).toContain("Para repasar");
    expect(fin).toContain("Relee la página 134.");
  });

  it("foto manuscrita (FotoManuscrita): convierte comentario, página y pregunta, pero nunca el fragmento del alumno", async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(Response.json({ legible: true, id: "f1", token: "t1", texto: "En la página 14 escribí mas." }))
      .mockResolvedValueOnce(Response.json({
        ok: true,
        cumple: false,
        comentario: "Lo evalúo con los criterios del párrafo analizante (p. 7).",
        errores: [{
          tipo: "Acentuación",
          tema: "acentuacion",
          fragmento: "En la página 14 escribí mas.",
          pregunta: "Revisa la tilde diacrítica (p. 14).",
          pagina: 14,
        }],
      }));
    vi.stubGlobal("fetch", fetch);

    const archivo = new File(["img"], "hoja.jpg", { type: "image/jpeg" });
    await act(async () => raiz.render(h(FotoManuscrita, {
      archivoInicial: archivo,
      consultaInicial: "Revisa mi párrafo",
    })));

    const confirmar = [...contenedor.querySelectorAll("button")].find((b) => b.textContent?.includes("Sí, es lo que escribí"))!;
    await act(async () => confirmar.click());

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("(p. 3)");
    expect(texto).toContain("· p. 10");
    expect(texto).toContain("Revisa la tilde diacrítica (p. 10).");
    expect(texto).toContain("En la página 14 escribí mas.");
    expect(texto).not.toContain("(p. 7)");
    expect(texto).not.toContain("· p. 14");
    expect(texto).not.toContain("· p. 6");
  });

  it("centro de control (Vistas): convierte burbujas de EDÜKA y PorCorregir (incluye Fuente:), no al alumno", async () => {
    const pregunta = {
      turno_id: "t1", sesion_id: "s1", alumno: 1, ensayo: false, rol: "user",
      texto: "¿Qué dice la página 14?", creado: "2026-12-20T10:00:00Z",
      politica: null, valoracion: null, tipo_error: null, detalle: null, validado: null,
      version: null, sin_respaldo: false, causa: null, nota: null, resuelta: null, paginas: null,
    };
    const respuesta = {
      ...pregunta, turno_id: "t2", rol: "assistant",
      texto: "Tilde diacrítica (p. 14).\n\nFuente: material del curso (p. 14).",
      politica: "explicar", version: "abc123",
    };

    await act(async () => raiz.render(h("div", null,
      h(Hilo, {
        conversacion: {
          sesionId: "s1", alumno: 1, ensayo: false, ultimo: respuesta.creado,
          casos: [{ pregunta, respuestas: [respuesta] }],
        },
      }),
      h(PorCorregir, {
        filas: [{
          turno_id: "t3", sesion_id: "s2", alumno: 2, ensayo: false,
          texto: "Repaso del manual (p. 145).", creado: "2026-12-20T11:00:00Z",
          version: "abc123", causa: "manual", nota: "", resuelta: false,
        }],
        nombres: new Map(),
      }),
    )));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("¿Qué dice la página 14?");
    expect(texto).toContain("Tilde diacrítica (p. 10).");
    expect(texto).toContain("Fuente: material del curso (p. 10).");
    expect(texto).toContain("Repaso del manual (p. 141).");
    expect(texto).not.toContain("(p. 14)");
    expect(texto).not.toContain("(p. 145)");
    expect(texto).not.toContain("(p. 6)");
  });

  it("sala docente (Resumen y armarPanel): ubica el tema por PDF y pinta páginas impresas", async () => {
    const ahora = new Date("2026-12-20T15:00:00Z");
    const turnos: FilaTurno[] = [
      { sesion_id: "s1", alumno: "a@up.edu.pe", de_demo: false, rol: "user", texto: "¿Cuándo lleva tilde más?", paginas: null, creado: "2026-12-19T10:00:00Z" },
      { sesion_id: "s1", alumno: "a@up.edu.pe", de_demo: false, rol: "assistant", texto: "Regla (p. 14).\n\nFuente: material del curso (p. 14).", paginas: [{ page: 14 }], creado: "2026-12-19T10:00:05Z" },
    ];
    const pruebas: FilaPrueba[] = [{
      sesion_id: "s1", alumno: "a@up.edu.pe", de_demo: false, actualizado: "2026-12-19T10:05:00Z",
      estado: {
        tema: "tildes",
        indice: 3,
        aciertos: 1,
        preguntas: [
          { enunciado: "¿Tilde en «más»?", opciones: { A: "Sí", B: "No" }, correcta: "A", elegida: "B", por_que: "Diacrítica (p. 14)." },
          { enunciado: "¿Tilde en «té»?", opciones: { A: "Sí", B: "No" }, correcta: "A", elegida: "B", por_que: "Diacrítica (p. 14)." },
          { enunciado: "¿Tilde en «él»?", opciones: { A: "Sí", B: "No" }, correcta: "A", elegida: "A", por_que: "Diacrítica (p. 14)." },
        ],
      },
    }];

    const datos = armarPanel(turnos, pruebas, { ahora });
    // El panel sigue ubicando Acentuación con la página del PDF (14).
    expect(datos.temas[0].tema.id).toBe(temaPorId("acentuacion")!.id);
    expect(datos.acciones[0].texto).toContain("pp. 8–15");
    expect(datos.acciones[0].texto).not.toContain("pp. 12–19");

    await act(async () => raiz.render(h(Resumen, {
      datos,
      practica: null,
      directorio: {},
      enlace: (v) => `/docente?vista=${v}`,
      enlaceAlumno: (id) => `/docente?alumno=${id}`,
    })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("pp. 8–15");
    expect(texto).not.toContain("pp. 12–19");
    expect(texto).not.toContain("pp. 4–11");
  });

  it("quiz y simulacros (ResultadoPregunta): convierte la explicación con «manual, p. N», nunca enunciado ni respuestas", async () => {
    const item: ItemQuiz = {
      id: "q1",
      tema: "acentuacion",
      formato: "texto",
      enunciado: "Revisa la regla de la p. 14 y responde.",
      texto: "En la p. 14 aparece el ejemplo.",
      campos: [{ id: "0", etiqueta: "Palabra", opciones: [] }],
    };
    const resultado: ResultadoQuiz = {
      id: "q1",
      tema: "acentuacion",
      formato: "texto",
      puntos: 0,
      maximo: 1,
      tipoError: "tilde",
      fraccion: 0,
      mal: ["0"],
      faltas: [],
      clave: { "0": "más (p. 14)" },
      explicacion: "Tu respuesta «p. 14» no lleva tilde. Revisa el manual, p. 14 (manual, p. 7).",
    };

    await act(async () => raiz.render(h(ResultadoPregunta, {
      item,
      respuesta: { "0": "mas (p. 14)" },
      resultado,
    })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("Revisa la regla de la p. 14 y responde.");
    expect(texto).toContain("En la p. 14 aparece el ejemplo.");
    expect(texto).toContain("mas (p. 14)");
    expect(texto).toContain("más (p. 14)");
    const explicacion = [...contenedor.querySelectorAll("p.quiz-texto")].at(-1)?.textContent ?? "";
    expect(explicacion).toBe("Tu respuesta «p. 14» no lleva tilde. Revisa el manual, p. 10 (manual, p. 3).");
    expect(explicacion).not.toContain("manual, p. 14");
    expect(explicacion).not.toContain("manual, p. 6");
  });

  it("sala docente (Panel / TemasYErrores): convierte fallo.porQue y rangos de tema, nunca el enunciado", async () => {
    const ahora = new Date("2026-12-20T15:00:00Z");
    const pruebas: FilaPrueba[] = [{
      sesion_id: "s1", alumno: "a@up.edu.pe", de_demo: false, actualizado: "2026-12-19T10:05:00Z",
      estado: {
        tema: "tildes",
        indice: 2,
        aciertos: 0,
        preguntas: [
          {
            enunciado: "Según la p. 14, ¿lleva tilde «más»?",
            opciones: { A: "Sí", B: "No" },
            correcta: "A",
            elegida: "B",
            por_que: "Diacrítica (p. 14) y párrafo (manual, p. 7).",
          },
        ],
      },
    }];

    const datos = armarPanel([], pruebas, { ahora });
    await act(async () => raiz.render(h(TemasYErrores, { datos })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("pp. 8–15");
    expect(texto).not.toContain("pp. 12–19");
    expect(texto).not.toContain("pp. 4–11");
    expect(texto).toContain("Según la p. 14, ¿lleva tilde «más»?");
    expect(texto).toContain("Diacrítica (p. 10) y párrafo (manual, p. 3).");
    expect(texto).not.toContain("Diacrítica (p. 14)");
    expect(texto).not.toContain("manual, p. 7");
    expect(texto).not.toContain("Diacrítica (p. 6)");
  });

  it("Mi repaso (app/repaso/page): convierte fallo.porQue y rangos de tema, nunca el enunciado ni lo del alumno", async () => {
    const ahora = new Date("2026-12-20T15:00:00Z");
    const pruebas: FilaPrueba[] = [{
      sesion_id: "s1", alumno: "yo", de_demo: false, actualizado: "2026-12-19T10:05:00Z",
      estado: {
        tema: "tildes",
        indice: 2,
        aciertos: 0,
        preguntas: [
          {
            enunciado: "Según la p. 14, ¿lleva tilde «más»?",
            opciones: { A: "Sí", B: "No" },
            correcta: "A",
            elegida: "B",
            por_que: "Tilde diacrítica (p. 14). Ver manual, p. 7.",
          },
          {
            enunciado: "¿Lleva tilde «té»?",
            opciones: { A: "Sí", B: "No" },
            correcta: "A",
            elegida: "B",
            por_que: "Repaso en p. 145.",
          },
        ],
      },
    }];
    const panel = armarPanel([], pruebas, { incluirDemo: true, ahora });
    mocksRepaso.datos = {
      turnos: [],
      pruebas: { total: 1, temas: panel.temas },
      errores: [{ turno_id: "t1", texto: "En la página 14 escribí mas.", tipo_error: "Acentuación", detalle: "tilde" }],
      practicas: [],
      quizzes: [],
    };

    const vista = await Repaso();
    await act(async () => raiz.render(vista));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("Repasa pp. 8–15 del manual.");
    expect(texto).not.toContain("pp. 12–19");
    expect(texto).not.toContain("pp. 4–11");
    expect(texto).toContain("Según la p. 14, ¿lleva tilde «más»?");
    expect(texto).toContain("Tilde diacrítica (p. 10). Ver manual, p. 3.");
    expect(texto).toContain("Repaso en p. 141.");
    expect(texto).toContain("En la página 14 escribí mas.");
    expect(texto).not.toContain("Tilde diacrítica (p. 14)");
    expect(texto).not.toContain("Ver manual, p. 7");
    expect(texto).not.toContain("Repaso en p. 145");
    expect(texto).not.toContain("Tilde diacrítica (p. 6)");
  });

  it("pruebas (/pruebas): convierte solo los turnos de EDÜKA al leer la conversación, nunca los del alumno", async () => {
    mocksPruebas.simulados = [{
      numero: 1, nombre: "Ana Inventada", ultima: "2026-12-24T15:00:00Z",
      conversaciones: 1, practicas: 0, quizzes: 0, prueba: "sin empezar",
    }];
    mocksPruebas.turnos = [
      {
        sesion_id: "s1", turno_id: "t2", rol: "assistant", creado: "2026-12-24T15:00:05Z",
        texto: "Revisa el párrafo (p. 7) y la tilde diacrítica (p. 14).\n\nFuente: material del curso (p. 14).",
      },
      {
        sesion_id: "s1", turno_id: "t1", rol: "user", creado: "2026-12-24T15:00:00Z",
        texto: "¿Qué dice la página 14 y la p. 7?",
      },
    ];

    const vista = await resolverServidor(await Pruebas({ searchParams: Promise.resolve({ alumno: "1" }) }));
    await act(async () => raiz.render(vista));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("¿Qué dice la página 14 y la p. 7?");
    expect(texto).toContain("Revisa el párrafo (p. 3) y la tilde diacrítica (p. 10).");
    expect(texto).toContain("Fuente: material del curso (p. 10).");
    expect(texto).not.toContain("(p. 7)");
    expect(texto).not.toContain("(p. 14)");
    expect(texto).not.toContain("(p. 6)");
  });

  it("diagnóstico (diagnostico/Vistas): convierte clave.porque, nunca consigna, respuesta ni clave", async () => {
    const forma: FormaPrueba = {
      forma: "A",
      version: "1",
      contenido: {
        instrucciones: "",
        preguntas: [{
          id: "q1",
          tipo: "texto",
          consigna: "Según la p. 14, corrige la palabra.",
          texto: "En la p. 14 aparece el ejemplo.",
          opciones: null,
        }],
        parrafo: { id: "p1", consigna: "Corrige el párrafo.", texto: "Texto sin cambios." },
      },
      claves: {
        preguntas: [{
          id: "q1",
          unidad: 1,
          contenido: "acentuacion",
          tipo: "texto",
          puntos: 1,
          clave: ["más (p. 14)"],
          porque: "Regla de tilde diacrítica (manual, p. 14), párrafo (p. 7) y repaso (p. 145).",
        }],
        parrafo: { puntos: 1, errores: [{ id: "e1", contenido: "acentuacion", fragmento: "Texto", correccion: ["Texto"] }] },
      },
    };
    const intento: Intento = {
      id: "i1",
      forma: "A",
      version: "1",
      respuestas: { preguntas: { q1: "mas (p. 14)" }, parrafo: "Texto sin cambios." },
      posicion: 2,
      empezado: "2026-12-20T10:00:00Z",
      actualizado: "2026-12-20T10:05:00Z",
      entregado: "2026-12-20T10:05:00Z",
      decisiones: [],
    };
    const correccion = corregir(intento, [forma]);

    await act(async () => raiz.render(h(AlumnoDiagnostico, {
      prueba: {
        persona: { etiqueta: "Alumno 1", correo: null, inscrito: true, ingreso: true, ensayo: false, intento },
        correccion,
      },
      formas: [forma],
    })));

    const texto = contenedor.textContent ?? "";
    expect(texto).toContain("Según la p. 14, corrige la palabra.");
    expect(texto).toContain("En la p. 14 aparece el ejemplo.");
    expect(texto).toContain("mas (p. 14)");
    expect(texto).toContain("más (p. 14)");
    expect(texto).toContain("Regla de tilde diacrítica (manual, p. 10), párrafo (p. 3) y repaso (p. 141).");
    expect(texto).not.toContain("manual, p. 14");
    expect(texto).not.toContain("(p. 7)");
    expect(texto).not.toContain("(p. 145)");
    expect(texto).not.toContain("manual, p. 6");
  });
});
