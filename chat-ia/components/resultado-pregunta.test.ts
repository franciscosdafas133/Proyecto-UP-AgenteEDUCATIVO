// @vitest-environment jsdom

import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { corregido, type ItemQuiz } from "@/lib/quiz-practico";
import ResultadoPregunta, { estadosCampos, tildesFalladas } from "./ResultadoPregunta";

// Salidas de `quiz_practico.corregir` sobre oraciones inventadas: id, formato, texto, campos propios (etiqueta y opciones),
// lo que respondió el alumno y el resultado. En los demás formatos hay un campo por palabra o por límite.
type Caso = [string, ItemQuiz["formato"], string, string[][], Record<string, string>, Record<string, unknown>];
const CASOS = [
  ["texto-bien", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {"0": "gato", "1": "almacén"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "gato", "1": "almacén"}}],
  ["texto-error", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {"0": "perro", "1": "almacén"}, {"fraccion": 0.5, "mal": ["0"], "faltas": [], "clave": {"0": "gato", "1": "almacén"}}],
  ["conjunciones-bien", "conjunciones", "Quiso ir, ___ llovía, ___ se quedó.", [["Primera"], ["Segunda"]], {"0": "pero", "1": "y"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "pero", "1": "y"}}],
  ["conjunciones-error", "conjunciones", "Quiso ir, ___ llovía, ___ se quedó.", [["Primera"], ["Segunda"]], {"0": "pero"}, {"fraccion": 0.5, "mal": ["1"], "faltas": [], "clave": {"0": "pero", "1": "y"}}],
  ["normativa-bien", "normativa", "Hubieron tres fiestas en mi cuadra.", [["Error"], ["Corrección"]], {"0": "Hubieron", "1": "Hubo"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "Hubieron", "1": "Hubo"}}],
  ["normativa-error", "normativa", "Hubieron tres fiestas en mi cuadra.", [["Error"], ["Corrección"]], {"0": "Hubieron", "1": "Habieron"}, {"fraccion": 0.5, "mal": ["1"], "faltas": [], "clave": {"0": "Hubieron", "1": "Hubo"}}],
  ["eleccion-bien", "eleccion", "___ vendrá mañana.", [["Primer espacio", "Él", "El"], ["Clase", "pronombre", "artículo"]], {"0": "Él", "1": "pronombre"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "Él", "1": "pronombre"}}],
  ["eleccion-error", "eleccion", "___ vendrá mañana.", [["Primer espacio", "Él", "El"], ["Clase", "pronombre", "artículo"]], {"0": "El", "1": "pronombre"}, {"fraccion": 0.5, "mal": ["0"], "faltas": [], "clave": {"0": "Él", "1": "pronombre"}}],
  ["puntuacion-bien", "puntuacion", "Si llueve mañana iremos al cine o al teatro", [], {"3": ",", "6": ";"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"3": ",", "6": ";"}}],
  ["puntuacion-error", "puntuacion", "Si llueve mañana iremos al cine o al teatro", [], {"3": ";", "8": ","}, {"fraccion": 0.0, "mal": ["3", "6", "8"], "faltas": [], "clave": {"3": ",", "6": ";"}}],
  ["proposiciones-bien", "proposiciones", "Ana canta y Luis baila", [], {"0": "(", "2": ")", "3": "(", "5": ")"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "(", "2": ")", "3": "(", "5": ")"}}],
  ["proposiciones-error", "proposiciones", "Ana canta y Luis baila", [], {"0": "(", "2": ")(", "5": ")"}, {"fraccion": 0.5, "mal": ["2", "3"], "faltas": [], "clave": {"0": "(", "2": ")", "3": "(", "5": ")"}}],
  ["adjetivos-bien", "adjetivos", "La casa azul tiene puertas anchas", [], {"2": "1", "5": "4"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"2": "1", "5": "4"}}],
  ["adjetivos-error", "adjetivos", "La casa azul tiene puertas anchas", [], {"0": "1", "2": "4", "5": "4"}, {"fraccion": 0.0, "mal": ["2", "0"], "faltas": [], "clave": {"2": "1", "5": "4"}}],
  ["adverbios-bien", "adverbios", "Hoy Luis corrió muy lejos", [], {"0": "2", "3": "4", "4": "2"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "2", "3": "4", "4": "2"}}],
  ["adverbios-error", "adverbios", "Hoy Luis corrió muy lejos", [], {"0": "2", "3": "2", "4": "2"}, {"fraccion": 0.6666666666666666, "mal": ["3"], "faltas": [], "clave": {"0": "2", "3": "4", "4": "2"}}],
  ["marcar-bien", "marcar", "La casa azul tiene puertas anchas y ventanas limpias.", [], {"2": "x", "5": "x", "8": "x"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"2": "x", "5": "x", "8": "x"}}],
  ["marcar-error", "marcar", "La casa azul tiene puertas anchas y ventanas limpias.", [], {"2": "x", "5": "x", "7": "x"}, {"fraccion": 0.3333333333333333, "mal": ["8", "7"], "faltas": [], "clave": {"2": "x", "5": "x", "8": "x"}}],
  ["sopa-bien", "sopa", "HOYA\nXAQU\nLUIZ\nAQUI", [], {"0": "aqui, hoy"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "hoy, aquí"}}],
  ["sopa-error", "sopa", "HOYA\nXAQU\nLUIZ\nAQUI", [], {"0": "hoy, luiz"}, {"fraccion": 0.25, "mal": ["0"], "faltas": [], "clave": {"0": "hoy, aquí"}}],
  ["sintaxis-bien", "sintaxis", "Mi tío canta boleros.", [], {"limite": "2 S/P", "grupos": "1-1:N;2-2:N;3-3:OD"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"limite": "2 S/P", "grupos": "1-1:N;2-2:N;3-3:OD"}, "grupos": [{"inicio": 1, "fin": 1, "sigla": "N", "puntos": 1.0}, {"inicio": 2, "fin": 2, "sigla": "N", "puntos": 1.0}, {"inicio": 3, "fin": 3, "sigla": "OD", "puntos": 1.0}]}],
  ["sintaxis-error", "sintaxis", "Mi tío canta boleros.", [], {"limite": "2 S/P", "grupos": "1-1:N;2-2:N;3-3:C"}, {"fraccion": 0.75, "mal": ["3-3"], "faltas": [], "clave": {"limite": "2 S/P", "grupos": "1-1:N;2-2:N;3-3:OD"}, "grupos": [{"inicio": 1, "fin": 1, "sigla": "N", "puntos": 1.0}, {"inicio": 2, "fin": 2, "sigla": "N", "puntos": 1.0}, {"inicio": 3, "fin": 3, "sigla": "C", "puntos": 0.0}]}],
  ["viejo-bien", "sintaxis", "Mi tío canta boleros.", [], {"limite": "2 S/P", "1": "N", "2": "N", "3": "OD"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"limite": "2 S/P", "1": "N", "2": "N", "3": "OD"}}],
  ["viejo-error", "sintaxis", "Mi tío canta boleros.", [], {"limite": "2 P/S", "limite2": "3 S/P", "1": "N", "2": "N", "3": "C"}, {"fraccion": 0.25, "mal": ["limite", "3", "limite2"], "faltas": [], "clave": {"limite": "2 S/P", "3": "OD", "1": "N", "2": "N"}}],
  ["tilde-perdonada", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {"0": "gato", "1": "almacen"}, {"fraccion": 0.75, "mal": [], "faltas": [{"escrita": "almacen", "correcta": "almacén"}], "clave": {"0": "gato", "1": "almacén"}}],
  ["tilde-parcial", "texto", "Rocio compro un sofa azul.", [["Oración con tildes"]], {"0": "Rocío compro un sofá azul."}, {"fraccion": 0.6666666666666666, "mal": ["0"], "faltas": [{"escrita": "compro", "correcta": "compró"}], "clave": {"0": "Rocío compró un sofá azul."}}],
  ["tilde-ninguna", "texto", "Rocio compro un sofa azul.", [["Oración con tildes"]], {"0": "Rocio compro un sofa azul."}, {"fraccion": 0.0, "mal": ["0"], "faltas": [], "clave": {"0": "Rocío compró un sofá azul."}}],
  ["lista-parcial", "texto", "El camión llevó pan, queso y miel.", [["Sustantivos encontrados (sepáralos con comas)"]], {"0": "camión, pan, llevó"}, {"fraccion": 0.25, "mal": ["0"], "faltas": [], "clave": {"0": "camión, pan, queso, miel"}}],
  ["lista-sin-puntos", "texto", "El camión llevó pan, queso y miel.", [["Sustantivos encontrados (sepáralos con comas)"]], {"0": "pan, llevó, azul"}, {"fraccion": 0.0, "mal": ["0"], "faltas": [], "clave": {"0": "camión, pan, queso, miel"}}],
  ["valida", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {"0": "minino", "1": "almacén"}, {"fraccion": 1.0, "mal": [], "faltas": [], "clave": {"0": "gato", "1": "almacén"}, "explicacion": "Tu respuesta «minino» también es válida. Nombra lo mismo.\n\nExplicación inventada."}],
  ["pendiente", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {"0": "minino", "1": "almacén"}, {"fraccion": 0.5, "mal": ["0"], "faltas": [], "clave": {"0": "gato", "1": "almacén"}, "pendiente": "alternativas"}],
  ["vacia", "texto", "El gato duerme.", [["Animal que duerme"], ["Lugar donde se guarda el carbón"]], {}, {"fraccion": 0.0, "mal": ["0", "1"], "faltas": [], "clave": {"0": "gato", "1": "almacén"}}],
] as unknown as Caso[];

function datos(id: string, cambios: Record<string, unknown> = {}) {
  const [, formato, texto, propios, respuesta, salida] = CASOS.find((c) => c[0] === id)!;
  const palabras = texto.split(" ");
  const campos = propios.length ? propios.map(([etiqueta, ...opciones], i) => ({ id: String(i), etiqueta, opciones }))
    : formato === "sopa" ? [{ id: "0", etiqueta: "Palabras encontradas", opciones: [] }]
      : formato === "puntuacion" || formato === "proposiciones"
        ? [...palabras, ""].map((_, i) => ({ id: String(i), etiqueta: `Límite ${i}`, opciones: ["signo"] }))
        : [...(formato === "sintaxis" ? [["limite", "Límite entre sujeto y predicado"], ["limite2", "Vuelta al predicado"]] : []),
          ...palabras.map((palabra, i) => [String(i), palabra])].map(([campo, etiqueta]) => ({ id: campo, etiqueta, opciones: ["opción"] }));
  const item = { id, tema: "sujeto", formato, enunciado: "Consigna.", texto, campos } as ItemQuiz;
  const { resultados: [resultado] } = corregido.parse({ ok: true, resultados: [
    { id, tema: "sujeto", formato, puntos: salida.fraccion, maximo: 1, tipoError: "", explicacion: "", ...salida, ...cambios }] });
  return { item, respuesta, resultado };
}
function pintar(props: Parameters<typeof ResultadoPregunta>[0]) {
  const nodo = document.createElement("div");
  nodo.innerHTML = renderToStaticMarkup(h(ResultadoPregunta, props));
  const textos = (selector: string) => [...nodo.querySelectorAll(selector)].map((n) => n.textContent);
  return {
    nodo,
    arriba: nodo.querySelector(".rp-estado")?.textContent,
    // Cada campo en una línea: estado, etiqueta, lo que respondió, la respuesta correcta y la frase.
    campos: [...nodo.querySelectorAll(".ag-res-linea")].map((fila) => [...fila.querySelectorAll(".ag-estado, .rp-campo > span")]
      .map((n) => n.textContent).join(" | ")),
    palabras: textos(".rp-palabra"),
    resumen: textos(".rp-resumen"),
  };
}
const ver = (id: string, cambios?: Record<string, unknown>) => pintar(datos(id, cambios));

describe("una respuesta correcta sale toda en verde", () => {
  it.each(CASOS.map(([id]) => id).filter((id) => id.endsWith("-bien")))("%s", (id) => {
    const { nodo, arriba } = ver(id);
    expect(arriba).toBe("✓ Correcto");
    expect(nodo.querySelectorAll('[data-estado="mal"], [data-estado="medias"], [data-marca="sobra"], [data-marca="falta"]')).toHaveLength(0);
    expect(nodo.querySelectorAll('[data-estado="bien"], [data-marca="bien"]').length).toBeGreaterThan(1);
    if (!id.startsWith("sintaxis")) expect(nodo.textContent).not.toContain("Respuesta correcta");
  });
});

it("el error de cada formato sale en rojo con su respuesta correcta y lo demás en verde", () => {
  expect(ver("texto-error")).toMatchObject({ arriba: "~ A medias", campos: [
    "✗ Incorrecto | Animal que duerme | perro | Respuesta correcta: gato", "✓ Correcto | Lugar donde se guarda el carbón | almacén"] });
  expect(ver("conjunciones-error").campos).toEqual([
    "✓ Correcto | Primera | pero", "✗ Incorrecto | Segunda | Respuesta correcta: y | Faltó responder."]);
  expect(ver("normativa-error").campos).toEqual([
    "✓ Correcto | Error | Hubieron", "✗ Incorrecto | Corrección | Habieron | Respuesta correcta: Hubo"]);
  expect(ver("eleccion-error").campos).toEqual([
    "✗ Incorrecto | Primer espacio | El | Respuesta correcta: Él | Solo falló la tilde.", "✓ Correcto | Clase | pronombre"]);
  expect(ver("puntuacion-error")).toMatchObject({ arriba: "✗ Incorrecto", campos: [
    "✗ Incorrecto | «mañana; iremos» | Respuesta correcta: «mañana, iremos»",
    "✗ Incorrecto | «cine o» | Respuesta correcta: «cine; o» | Faltó marcar: «;».",
    "✗ Incorrecto | «al, teatro» | Respuesta correcta: «al teatro» | Marcaste de más: «,»."] });
  expect(ver("proposiciones-error").campos).toEqual([
    "✓ Correcto | «(Ana»", "✗ Incorrecto | «canta) (y» | Respuesta correcta: «canta) y»",
    "✗ Incorrecto | «y Luis» | Respuesta correcta: «y (Luis» | Faltó marcar: «(».", "✓ Correcto | «baila)»"]);
  expect(ver("adjetivos-error").campos).toEqual([
    "✗ Incorrecto | La | casa (2) | Marcaste de más: La.", "✗ Incorrecto | azul | puertas (5) | Respuesta correcta: casa (2)",
    "✓ Correcto | anchas | puertas (5)"]);
  expect(ver("adverbios-error").campos).toEqual([
    "✓ Correcto | Hoy | corrió (3)", "✗ Incorrecto | muy | corrió (3) | Respuesta correcta: lejos (5)", "✓ Correcto | lejos | corrió (3)"]);
  // Resultado guardado antes de la pantalla por grupos.
  expect(ver("viejo-error")).toMatchObject({ arriba: "~ A medias", campos: [
    "✗ Incorrecto | Límite entre sujeto y predicado | tío | canta · P/S | Respuesta correcta: tío | canta · S/P",
    "✗ Incorrecto | Vuelta al predicado | canta | boleros. · S/P | Marcaste de más: Vuelta al predicado.",
    "✓ Correcto | tío | N", "✓ Correcto | canta | N", "✗ Incorrecto | boleros. | C | Respuesta correcta: OD"] });
  expect(ver("sintaxis-error").nodo.querySelector(".ag-resultado")).not.toBeNull();
  expect(ver("sintaxis-error").arriba).toBe("~ A medias");
});

it("al marcar palabras y en la sopa, cada palabra lleva su signo y su nombre", () => {
  expect(ver("marcar-error")).toMatchObject({ arriba: "~ A medias",
    palabras: ["✓ azul (bien marcada)", "✓ anchas (bien marcada)", "✗ ventanas (marcada de más)", "+ limpias. (faltó marcarla)"],
    resumen: ["+ Faltó marcar: limpias", "✗ Marcaste de más: ventanas"] });
  expect(ver("sopa-error").resumen).toEqual(["+ Faltó marcar: aquí", "✗ Marcaste de más: luiz"]);
});

it("un acierto parcial va en ámbar, y una tilde perdonada también", () => {
  expect(ver("tilde-perdonada").campos).toEqual(["✓ Correcto | Animal que duerme | gato",
    "~ A medias | Lugar donde se guarda el carbón | almacen | Respuesta correcta: almacén | Solo falló la tilde."]);
  expect(ver("tilde-parcial").campos[0]).toMatch(/^~ A medias .*Solo falló la tilde\.$/);
  expect(ver("tilde-ninguna")).toMatchObject({ arriba: "✗ Incorrecto", campos: [expect.stringMatching(/^✗ Incorrecto .*Solo fallaron las tildes\.$/)] });
  expect(ver("lista-parcial").campos).toEqual([
    "~ A medias | Sustantivos encontrados (sepáralos con comas) | camión, pan, llevó | Respuesta correcta: camión, pan, queso, miel"]);
  expect(ver("lista-sin-puntos").campos[0]).toMatch(/^✗ Incorrecto/);
});

const TIA = { escrita: "tia", correcta: "tía" };
const conFaltas = (item: ItemQuiz, respuesta: Record<string, string>, clave: Record<string, string>, fraccion: number, mal: string[], faltas = [TIA]) =>
  ({ item, respuesta, resultado: { ...datos("texto-error").resultado, clave, fraccion, mal, faltas } });

it("la palabra que falló se ve dentro de su campo, y abajo solo si no se sabe de cuál es", () => {
  const { item } = datos("texto-error");
  const abajo = (nodo: Element) => [...nodo.querySelectorAll("li:not(.ag-res-linea)")].map((li) => li.textContent);
  const clave = { 0: "Mi tía vive en Lima", 1: "almacén" };
  const una = pintar(conFaltas(item, { 0: "Mi tia vive en Lima", 1: "almacén" }, clave, 0.75, []));
  expect(una.campos).toEqual([
    "~ A medias | Animal que duerme | Mi tia vive en Lima | Respuesta correcta: Mi tía vive en Lima | tia → tía | Solo falló la tilde.",
    "✓ Correcto | Lugar donde se guarda el carbón | almacén"]);
  expect(abajo(una.nodo)).toEqual([]);
  // La misma falta en los dos campos, guardada dos veces: una en cada uno.
  const dos = pintar(conFaltas(item, { 0: "Mi tia", 1: "Tu tia" }, { 0: "Mi tía", 1: "Tu tía" }, 0.5, [], [TIA, TIA]));
  expect(dos.nodo.querySelectorAll(".rp-falta")).toHaveLength(2);
  expect(abajo(dos.nodo)).toEqual([]);
  // Guardada una vez: no se sabe de cuál es.
  const duda = pintar(conFaltas(item, { 0: "Mi tia", 1: "Tu tia" }, { 0: "Mi tía", 1: "Tu tía" }, 0.75, []));
  expect(duda.nodo.querySelector(".rp-falta")).toBeNull();
  expect(abajo(duda.nodo)).toEqual(["tia → tía"]);
  // Es el campo entero: ya se lee en la respuesta correcta.
  expect(ver("tilde-perdonada").nodo.textContent).not.toContain("→");
});

it("una falta sin dueño deja sin color la opción que el corrector anterior dio por buena", () => {
  const { item } = datos("eleccion-error");
  const viejo = conFaltas(item, { 0: "El", 1: "pronombre" }, { 0: "Él", 1: "pronombre" }, 0.75, [], [{ escrita: "El", correcta: "Él" }]);
  expect(estadosCampos(viejo.item, viejo.respuesta, viejo.resultado)).toEqual({ 0: null, 1: null });
  expect(pintar(viejo).nodo.textContent).toContain("El → Él");
  // La opción que está en `mal` sí se sabe.
  expect(estadosCampos(item, { 0: "El", 1: "artículo" }, { ...viejo.resultado, fraccion: 0.25, mal: ["1"] })).toEqual({ 0: null, 1: "mal" });
});

it("lo bien marcado no se repite en una línea, y el lector de pantalla lo oye en cada palabra", () => {
  for (const id of ["marcar-bien", "sopa-bien"]) {
    const { nodo, palabras, resumen } = ver(id);
    expect(resumen).toEqual([]);
    expect(palabras.every((p) => p?.endsWith("(bien marcada)"))).toBe(true);
    expect(nodo.querySelectorAll('[data-marca="bien"] .sr-only')).toHaveLength(palabras.length);
  }
});

it("la respuesta que aceptó la revisión va en verde", () => {
  const { nodo, arriba, campos } = ver("valida");
  expect(arriba).toBe("✓ Correcto");
  expect(campos[0]).toBe("✓ Correcto | Animal que duerme | minino");
  expect(nodo.textContent).toContain("también es válida");
});

it("sin responder: lo dice arriba y solo muestra las respuestas correctas", () => {
  expect(ver("vacia")).toMatchObject({ arriba: "– Sin respuesta", campos: [
    "Animal que duerme | Respuesta correcta: gato", "Lugar donde se guarda el carbón | Respuesta correcta: almacén"] });
  const { item, resultado } = datos("vacia");
  expect(pintar({ item, resultado }).arriba).toBe("– Sin respuesta");
});

it("sin certeza no hay color ni frase", () => {
  // La revisión quedó pendiente: igual que antes.
  const pendiente = ver("pendiente");
  expect(pendiente.arriba).toBeUndefined();
  expect(pendiente.nodo.querySelector("[data-estado]")).toBeNull();
  expect([...pendiente.nodo.querySelectorAll("li")].map((li) => li.textContent))
    .toEqual(["Animal que duerme · minino", "Animal que duerme · gato", "Lugar donde se guarda el carbón · almacén"]);
  // La nota no cuadra con los errores guardados, o falta la clave.
  for (const cambios of [{ mal: [] }, { fraccion: 0.8 }, { clave: undefined }]) {
    expect(ver("texto-error", cambios).nodo.querySelector(".rp-campo, .ag-res-linea")).toBeNull();
  }
  // La falta no aparece en ningún campo, o aparece en dos: no se sabe de cuál es.
  const { item, respuesta, resultado } = datos("tilde-perdonada");
  expect(estadosCampos(item, respuesta, { ...resultado, faltas: [{ escrita: "sofa", correcta: "sofá" }] })).toEqual({ 0: null, 1: null });
  expect(estadosCampos(item, { 0: "almacen", 1: "almacen" }, { ...resultado, clave: { 0: "almacén", 1: "almacén" } })).toEqual({ 0: null, 1: null });
  expect(pintar({ item, respuesta, resultado: { ...resultado, faltas: [{ escrita: "sofa", correcta: "sofá" }] } }).nodo.textContent).toContain("sofa → sofá");
});

it("la redacción corregida solo agrega el estado", () => {
  const item: ItemQuiz = { id: "r", tema: "correo", formato: "redaccion", enunciado: "Redacta.", texto: "",
    campos: [{ id: "respuesta", etiqueta: "Tu redacción", opciones: [] }] };
  const resultado = { id: "r", tema: "correo", formato: "redaccion" as const, puntos: 1, maximo: 2, tipoError: "", fraccion: 0.5,
    mal: ["respuesta"], faltas: [{ escrita: "dia", correcta: "día" }], explicacion: "Falta la despedida." };
  const { arriba, nodo } = pintar({ item, respuesta: { respuesta: "Buen dia." }, resultado });
  expect(arriba).toBe("~ A medias");
  expect([...nodo.querySelectorAll("li")].map((li) => li.textContent)).toEqual(["Tu redacción · Buen dia.", "dia → día"]);
  expect(pintar({ item, respuesta: { respuesta: "Buen dia." }, resultado: { ...resultado, pendiente: "redaccion" } }).arriba).toBeUndefined();
});

it("«Solo falló la tilde» no vale para la ñ, la diéresis ni otra diferencia", () => {
  expect(tildesFalladas("arbol", "árbol")).toBe(1);
  expect(tildesFalladas("a\u0301rbol", "árbol")).toBe(0);
  expect(tildesFalladas("cámion", "camión")).toBe(1);
  expect(tildesFalladas("Rocio compro", "Rocío compró")).toBe(2);
  expect(tildesFalladas("ano", "año")).toBe(0);
  expect(tildesFalladas("pinguino", "pingüino")).toBe(0);
  expect(tildesFalladas("Arboles", "árbol")).toBe(0);
  expect(tildesFalladas("el sofa, rojo", "el sofá rojo")).toBe(0);
});

it("cuenta las tildes por palabra aunque las una un guion o un signo", () => {
  expect(tildesFalladas("etico-politico", "ético-político")).toBe(2);
  expect(tildesFalladas("ético-politico", "ético-político")).toBe(1);
  expect(tildesFalladas("etico—politico", "ético—político")).toBe(2);
  expect(tildesFalladas("etico – politico", "ético – político")).toBe(2);
  expect(tildesFalladas("¿Que paso?,¡corrio!", "¿Qué pasó?,¡corrió!")).toBe(3);
  expect(tildesFalladas("el (sofa).", "el (sofá)")).toBe(1);
  // Otro signo, otro número de palabras o una tilde suelta: no se sabe.
  expect(tildesFalladas("etico politico", "ético-político")).toBe(0);
  expect(tildesFalladas("etico—politico", "ético-político")).toBe(0);
  expect(tildesFalladas("etico", "ético-político")).toBe(0);
  expect(tildesFalladas("sofa \u0301 rojo", "sofá  rojo")).toBe(0);
  expect(tildesFalladas("\u0301-sofa", "-sofá")).toBe(0);
  const { item, resultado } = datos("texto-error");
  const una = pintar({ item, respuesta: { 0: "etico-politico", 1: "almacén" }, resultado: { ...resultado, clave: { 0: "ético-político", 1: "almacén" } } });
  expect(una.campos[0]).toMatch(/Solo fallaron las tildes\.$/);
});
