import { describe, expect, it } from "vitest";
import { armado, avisoArmado, corregido, desfaseServidor, enlaceQuiz, estadoQuiz, limpiarRespuestas, MAX_ITEMS_RESPUESTAS, modoDelPedido, modoQuiz, PALABRA_QUIZ, pedidoQuiz, pideFoto, pideQuiz, restanteQuiz, simulacros, type EstadoQuiz } from "./quiz-practico";

describe("entrada desde el chat", () => {
  it.each([
    "Hazme un quiz de puntuación", "Quiero practicar para mi parcial", "Quiz de adjetivos y adverbios",
    "Prepara un simulacro para mi final", "Quiero un cuestionario de voz pasiva",
    "Quiero practicar para mi práctica calificada 2", "PC1",
    // Con erratas también.
    "quiero hacfer un quizz", "quizz de tildes", "hazme un quis", "dame un kiz de comas",
    "quiero un cuestonario", "quiero hacer un exámen", "hagamos una prueva",
  ])("abre el quiz para %s", (p) => expect(pideQuiz(p)).toBe(true));

  it.each([
    "¿Cómo se escribe quisiera?", "¿Lleva tilde «quizás»?", "Explícame el uso de la coma", "¿Qué es la prueba de la sustitución?",
  ])("no abre el quiz para %s", (p) => expect(pideQuiz(p)).toBe(false));

  it("no confunde «quizás» con «quiz»", () => {
    expect(PALABRA_QUIZ.test("quiero saber si quizás lleva tilde")).toBe(false);
    expect(pideQuiz("quiero saber si quizás lleva tilde")).toBe(false);
  });

  it.each([
    "Quiero revisar una foto de mi párrafo", "¿Puedo cargar un PDF de mi tarea?",
    "Quiero revisar mi ejercicio escrito a mano", "Tengo una foto con mis respuestas",
    "Quiero subir una imagen JPEG de mi texto",
  ])("abre la revisión para %s", (p) => expect(pideFoto(p)).toBe(true));

  it("distingue el examen final de una pregunta sobre signos al final de una oración", () => {
    expect(modoDelPedido("Quiero practicar para mi final")).toBe("final");
    expect(modoDelPedido("Simulacro de parcial")).toBe("parcial");
    expect(modoDelPedido("Quiero un quiz sobre los signos al final de una oración")).toBe("temas");
    expect(pideQuiz("¿Cuándo termina el párrafo?")).toBe(false);
    expect(pideFoto("¿Qué categoría gramatical tiene la palabra foto?")).toBe(false);
  });
});

describe("simulacros", () => {
  it.each([
    ["PC1", "practica-1"], ["pc 3", "practica-3"], ["Quiero practicar para mi práctica calificada número 2", "practica-2"],
    ["Simulacro de la Práctica 1", "practica-1"], ["parcial", "parcial"], ["Hazme un quiz del parcial", "parcial"],
    ["Quiero dar un final", "final"], ["Simulacro del final", "final"],
    ["Quiero practicar 3 ejercicios de coma", "temas"], ["PC4", "temas"], ["Quiz de tildes", "temas"],
    ["mañana es mi parcial, hazme un quiz", "parcial"], ["quiz sobre el parcial", "parcial"],
    ["Simulacro del parcial de mañana", "parcial"], ["Para mi final de Lenguaje", "final"], ["Simulacro del final por favor", "final"],
    ["Quiero un simulacro del examen final", "final"],
    ["práctica calificada n.° 2", "practica-2"], ["PC-1", "practica-1"], ["PC n.º 3", "practica-3"],
    ["Quiz de la práctica 1 de mañana", "practica-1"],
    ["hazme un final feliz", "temas"], ["final de la oración", "temas"], ["quiz final de acentuación", "temas"],
    ["quiz sobre el final de la oración", "temas"], ["hazme un quiz de práctica 3 preguntas de tildes", "temas"],
  ])("«%s» arma %s", (pedido, modo) => expect(modoDelPedido(pedido)).toBe(modo));

  it("ofrece las cinco evaluaciones del calendario, con la próxima primero", () => {
    const modos = (proxima: string | null) => simulacros(proxima).map((s) => s.modo);
    expect(modos(null)).toEqual(["practica-1", "parcial", "practica-2", "practica-3", "final"]);
    expect(modos("practica-2")).toEqual(["practica-2", "practica-3", "final", "practica-1", "parcial"]);
    expect([...modos(null), "temas"].sort()).toEqual([...modoQuiz.options].sort());
    expect(simulacros(null)[0].nombre).toBe("Simulacro de la Práctica 1 · 13 de enero");
  });
});

describe("enlaces al quiz dentro del chat", () => {
  const origen = "https://pluma.example/";
  it("reconoce el enlace que da EDÜKA y el de un intento guardado", () => {
    expect(enlaceQuiz("/quiz?pedir=voz%20pasiva", origen)).toEqual({ pedido: "voz pasiva" });
    expect(enlaceQuiz("/quiz", origen)).toEqual({ pedido: "" });
    expect(enlaceQuiz("https://pluma.example/quiz/?id=abc", origen)).toEqual({ pedido: "", id: "abc" });
  });
  it("deja pasar los demás enlaces", () => {
    expect(enlaceQuiz("/repaso", origen)).toBeNull();
    expect(enlaceQuiz("https://otro.example/quiz?pedir=coma", origen)).toBeNull();
    expect(enlaceQuiz("https://dle.rae.es/quiz", origen)).toBeNull();
  });
});

describe("reloj del quiz con la hora de la computadora desfasada", () => {
  const HORA = 60 * 60_000;
  const QUINCE = 15 * 60_000;
  const servidor = 1_800_000_000_000;
  const vista = { finaliza: servidor + QUINCE, restante: QUINCE };

  it.each([
    ["atrasada una hora", -HORA],
    ["adelantada una hora", HORA],
    ["en hora", 0],
  ])("con la computadora %s muestra los 15 minutos elegidos", (_, corrimiento) => {
    const local = servidor + corrimiento;
    const desfase = desfaseServidor(servidor, local);
    expect(restanteQuiz(vista, local, desfase)).toBe(QUINCE);
    // Un minuto después en la computadora, quedan 14.
    expect(restanteQuiz(vista, local + 60_000, desfase)).toBe(QUINCE - 60_000);
  });

  it("antes del arreglo, la computadora atrasada una hora mostraba 75 minutos", () => {
    expect(restanteQuiz(vista, servidor - HORA, 0)).toBe(75 * 60_000);
  });

  it("en pausa usa el tiempo guardado y sin hora del servidor no corrige", () => {
    expect(restanteQuiz({ finaliza: null, restante: QUINCE }, 0, 123)).toBe(QUINCE);
    expect(desfaseServidor(undefined, 5)).toBe(0);
    expect(restanteQuiz({ finaliza: servidor, restante: null }, servidor + 1, 0)).toBe(0);
  });
});

describe("imagen del ejercicio", () => {
  const vista = (imagen: unknown) => armado.safeParse({
    ok: true, tiempos: [10, 5, 1],
    secciones: [{ titulo: "Redacción", puntos: 3, items: [{ id: "a", tema: "sujeto", formato: "redaccion", enunciado: "Describa la imagen.", texto: "" }] }],
    vistas: [{ id: "a", tema: "sujeto", formato: "redaccion", enunciado: "Describa la imagen.", texto: "",
      campos: [{ id: "respuesta", etiqueta: "Tu redacción", opciones: [] }], imagen }],
  });

  it("acepta un data URI de imagen con su descripción", () => {
    const r = vista({ src: "data:image/jpeg;base64,AAAA", alt: "Obreros almuerzan sobre una viga." });
    expect(r.success).toBe(true);
  });

  it("rechaza una imagen que no es data URI (no se cargan URLs externas)", () => {
    expect(vista({ src: "https://ejemplo.com/a.jpg", alt: "Algo" }).success).toBe(false);
    expect(vista({ src: "data:text/html;base64,AAAA", alt: "Algo" }).success).toBe(false);
  });
});

describe("avisos del motor al armar", () => {
  it("deja pasar solo los avisos conocidos", () => {
    expect(avisoArmado({ ok: false, error: "Elige un tema que entre en el quiz." })).toBe("Elige un tema que entre en el quiz.");
    expect(avisoArmado({ ok: false, error: "No encontré suficientes ejercicios distintos. Vuelve a intentar." }))
      .toBe("No encontré suficientes ejercicios distintos. Vuelve a intentar.");
  });

  it.each([
    { ok: false, error: "Traceback: KeyError en /srv/pluma/banco.py" },
    { ok: false, error: 42 },
    null,
    "texto",
  ])("cambia cualquier otro error por un aviso genérico (%j)", (motor) => {
    expect(avisoArmado(motor)).toBe("No pude armar un quiz con ejercicios comprobados.");
  });
});

describe("topes de las respuestas", () => {
  const ID = "00000000-0000-4000-8000-000000000001";
  const pedido = (respuestas: unknown) => pedidoQuiz.safeParse({ accion: "guardar", id: ID, respuestas, posicion: 0, version: 1 });

  it("acepta una redacción larga", () => {
    expect(pedido({ i1: { respuesta: "a".repeat(5000) } }).success).toBe(true);
  });

  it("rechaza demasiados ítems, demasiados campos o demasiado texto", () => {
    const items = Object.fromEntries(Array.from({ length: MAX_ITEMS_RESPUESTAS + 1 }, (_, i) => [`i${i}`, {}]));
    expect(pedido(items).success).toBe(false);
    expect(pedido({ i1: Object.fromEntries(Array.from({ length: 401 }, (_, i) => [String(i), "x"])) }).success).toBe(false);
    const largos = Object.fromEntries(Array.from({ length: 21 }, (_, i) => [`i${i}`, { respuesta: "a".repeat(5000) }]));
    expect(pedido(largos).success).toBe(false);
  });
});

describe("esquema y limpieza de grupos en análisis sintáctico", () => {
  const resultadoConGrupos = {
    id: "s1",
    tema: "sujeto",
    formato: "sintaxis" as const,
    puntos: 0.75,
    maximo: 1,
    tipoError: "Análisis sintáctico",
    fraccion: 0.75,
    mal: ["4-7"],
    faltas: [],
    clave: { limite: "2 S/P", grupos: "0-0:MD;1-1:N;3-7:C" },
    explicacion: "Análisis por grupos.",
    grupos: [
      { inicio: 0, fin: 0, sigla: "MD", puntos: 1 },
      { inicio: 1, fin: 1, sigla: "N", puntos: 1 },
      { inicio: 4, fin: 7, sigla: "C", puntos: 0.5 },
      { inicio: 2, fin: 2, sigla: "PO", puntos: -0.5 },
      { inicio: 3, fin: 3, sigla: "PS", puntos: 0, noPedido: true },
    ],
  };

  it("conserva `grupos` en `corregido` y `estadoQuiz`, y lo acepta ausente en intentos anteriores", () => {
    const ok = corregido.safeParse({ ok: true, resultados: [resultadoConGrupos] });
    expect(ok.success).toBe(true);
    if (ok.success) expect(ok.data.resultados[0].grupos).toEqual(resultadoConGrupos.grupos);

    const sinGrupos = { ...resultadoConGrupos };
    delete (sinGrupos as Partial<typeof resultadoConGrupos>).grupos;
    const viejo = corregido.safeParse({ ok: true, resultados: [sinGrupos] });
    expect(viejo.success).toBe(true);
    if (viejo.success) expect(viejo.data.resultados[0].grupos).toBeUndefined();

    const estado = estadoQuiz.safeParse({
      secciones: [{ titulo: "Sintaxis", puntos: 1, items: [{ id: "s1", tema: "sujeto", formato: "sintaxis", enunciado: "Analice.", texto: "El perro ladra." }] }],
      tiempos: [10, 5, 1],
      vistas: [{ id: "s1", tema: "sujeto", formato: "sintaxis", enunciado: "Analice.", texto: "El perro ladra.", campos: [] }],
      respuestas: { s1: { limite: "2 S/P", limite2: "", grupos: "0-0:MD" } },
      posicion: 0, restante: 0, finaliza: null,
      resultados: [resultadoConGrupos],
      entregado: true,
    });
    expect(estado.success).toBe(true);
    if (estado.success) expect(estado.data.resultados?.[0].grupos).toEqual(resultadoConGrupos.grupos);
  });

  it("limpiarRespuestas conserva `grupos` (incluso vacío) solo cuando viene en la respuesta", () => {
    const estado: EstadoQuiz = {
      secciones: [{ titulo: "Sintaxis", puntos: 1, items: [{ id: "s1", tema: "sujeto", formato: "sintaxis", enunciado: "Analice.", texto: "El perro ladra." }] }],
      tiempos: [10, 5, 1],
      vistas: [{
        id: "s1", tema: "sujeto", formato: "sintaxis", enunciado: "Analice.", texto: "El perro ladra.",
        campos: [
          { id: "limite", etiqueta: "Límite", opciones: ["1 S/P", "2 S/P", "1 P/S", "2 P/S", "ST/P", "OU – P"] },
          { id: "limite2", etiqueta: "Vuelta", opciones: ["1 S/P", "2 S/P"] },
          { id: "0", etiqueta: "El", opciones: ["MD", "N"] },
          { id: "1", etiqueta: "perro", opciones: ["MD", "N"] },
          { id: "2", etiqueta: "ladra.", opciones: ["MD", "N"] },
        ],
      }],
      respuestas: {}, posicion: 0, restante: 60_000, finaliza: Date.now() + 60_000,
      resultados: null, entregado: false, pausas: 0,
    };

    const conGrupos = limpiarRespuestas(estado, { s1: { limite: "2 S/P", limite2: "", grupos: "0-0:MD;1-1:N" } });
    expect(conGrupos.s1.grupos).toBe("0-0:MD;1-1:N");

    const conGruposVacio = limpiarRespuestas(estado, { s1: { limite: "ST/P", limite2: "", grupos: "" } });
    expect("grupos" in conGruposVacio.s1).toBe(true);
    expect(conGruposVacio.s1.grupos).toBe("");

    const guardado = (grupos: string) => limpiarRespuestas(estado, { s1: { limite: "2 S/P", grupos } }).s1.grupos;
    expect(guardado("esto no sirve; 9-9:N; 0-0:XX")).toBe("");
    expect(guardado("basura; 1-1:N ;0-0:MD;")).toBe("0-0:MD;1-1:N");
    // El tope cuenta el texto recibido, aunque empiece con un grupo legible.
    expect(guardado("0-0:MD".padEnd(2000, ";"))).toBe("0-0:MD");
    expect(guardado("0-0:MD".padEnd(2001, ";"))).toBe("");
    expect(guardado("0-0:MD".padEnd(5000, " "))).toBe("");

    const intentoViejo = limpiarRespuestas(estado, { s1: { limite: "2 S/P", "0": "MD", "1": "N" } });
    expect("grupos" in intentoViejo.s1).toBe(false);
    expect(intentoViejo.s1["0"]).toBe("MD");
  });
});
