import { createElement as h, type ReactNode } from "react";
import { prerenderToNodeStream } from "react-dom/static";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { avance, conteos, corregir, resumir, situacion, type Claves, type FormaPrueba, type Intento, type Persona } from "./diagnostico";
import type { Boton } from "@/components/diagnostico/Decidir";
import { revisarParrafo, type ErrorParrafo } from "./diagnostico-parrafo";

// Preguntas, claves y nombres inventados: los de verdad no entran al repositorio.

let equipo: boolean;
let falla: string | null;
let base: unknown;
let alumnos: unknown[] | null;
let galleta: string | undefined;
let pedidas: [string, unknown][];
let recibidos: { intento: string; botones: Boton[] }[];
const revalidar = vi.fn();

vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); },
  useRouter: () => ({ refresh: () => {} }),
}));
vi.mock("next/cache", () => ({ revalidatePath: (ruta: string) => revalidar(ruta) }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (nombre: string) => nombre === "eduka_ocultar_nombres" && galleta ? { value: galleta } : undefined }),
}));
// Se pinta igual, y queda anotado qué guardaría cada botón.
vi.mock("@/components/diagnostico/Decidir", async (original) => {
  const { Decidir } = await original<typeof import("@/components/diagnostico/Decidir")>();
  return { Decidir: (props: { intento: string; botones: Boton[] }) => { recibidos.push(props); return h(Decidir, props); } };
});
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({
    rpc: async (nombre: string, argumentos: unknown) => {
      pedidas.push([nombre, argumentos]);
      if (nombre === "es_equipo") return { data: equipo, error: null };
      if (nombre === "centro_alumnos") return alumnos ? { data: alumnos, error: null } : { data: null, error: { code: "57014" } };
      return falla ? { data: null, error: { code: falla } } : { data: base, error: null };
    },
  }),
}));

const id = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

type Error8 = [fragmento: string, correccion: string[], contenido: string];
const PARRAFOS: Record<string, { texto: string; errores: Error8[] }> = {
  A: {
    texto: "El arbol crecio rapido. Hubieron muchas flores pero nadie las vio. Ana Luis y Rosa llegaron tarde, asi que la casa que vivo estaba vacia.",
    errores: [
      ["arbol", ["árbol"], "acentuacion"], ["crecio", ["creció"], "acentuacion"], ["rapido", ["rápido"], "acentuacion"], ["Hubieron", ["Hubo"], "verbo"],
      ["flores pero", ["flores, pero"], "coma"], ["Ana Luis", ["Ana, Luis"], "coma"], ["asi", ["así"], "acentuacion"], ["casa que vivo", ["casa en la que vivo", "casa donde vivo"], "pronombres"],
    ],
  },
  B: {
    texto: "La cancion sono fuerte. Habian pocas sillas aunque nadie se quejo. Compramos pan queso y uvas, tambien el parque que fuimos era pequeño.",
    errores: [
      ["cancion", ["canción"], "acentuacion"], ["sono", ["sonó"], "acentuacion"], ["Habian", ["Había"], "verbo"], ["sillas aunque", ["sillas, aunque"], "coma"],
      ["quejo", ["quejó"], "acentuacion"], ["pan queso", ["pan, queso"], "coma"], ["tambien", ["también"], "acentuacion"], ["parque que fuimos", ["parque al que fuimos"], "pronombres"],
    ],
  },
};
const errores = (letra: string): ErrorParrafo[] =>
  PARRAFOS[letra].errores.map(([fragmento, correccion, contenido], i) => ({ id: `x${i + 1}`, contenido, fragmento, correccion }));

/** e01 a e06 son de marcar (la correcta es «b») y e07 a e12, de escribir. */
function forma(letra: string, conClaves = true): FormaPrueba {
  const ids = Array.from({ length: 12 }, (_, i) => `e${String(i + 1).padStart(2, "0")}`);
  const claves: Claves = {
    preguntas: ids.map((x, i) => ({
      id: x, unidad: 1, contenido: i < 6 ? "acentuacion" : "coma", tipo: i < 6 ? "opcion" : "texto", puntos: 1, porque: `Porque ${x}`,
      clave: i < 6 ? ["b"] : [`Ayer, Lía salió ${letra}${i}.`, `Lía salió ayer ${letra}${i}.`],
    })),
    parrafo: { puntos: 8, errores: errores(letra) },
  };
  return {
    forma: letra, version: "v1", claves: conClaves ? claves : null,
    contenido: {
      instrucciones: "Lee.", parrafo: { id: "p1", consigna: "Corrige.", texto: PARRAFOS[letra].texto },
      preguntas: ids.map((x, i) => ({ id: x, tipo: i < 6 ? "opcion" as const : "texto" as const, consigna: `Consigna ${letra}-${x}`, texto: null,
        opciones: i < 6 ? [{ id: "a", texto: "Opción uno" }, { id: "b", texto: "Opción dos" }] : null })),
    },
  };
}
const FORMAS = [forma("A"), forma("B")];

/** El párrafo con todo corregido menos los errores de esa lista. */
function parrafo(letra: string, sinCorregir: number[]) {
  return PARRAFOS[letra].errores.reduce((texto, [fragmento, [correccion]], i) =>
    sinCorregir.includes(i + 1) ? texto : texto.replace(fragmento, correccion), PARRAFOS[letra].texto);
}

/** `escritas`, una letra por cada pregunta de escribir: = igual a la clave, ~ igual salvo espacios, mayúscula y punto, ? de otra forma. */
function intento(n: number, letra: string, marcadas: string, escritas: string, sinCorregir: number[], datos: Partial<Intento> = {}): Intento {
  const preguntas: Record<string, string> = {};
  [...marcadas].forEach((opcion, i) => { preguntas[`e0${i + 1}`] = opcion; });
  [...escritas].forEach((modo, i) => {
    const clave = `Ayer, Lía salió ${letra}${i + 6}.`;
    preguntas[`e${String(i + 7).padStart(2, "0")}`] = modo === "=" ? clave : modo === "~" ? `  ayer,  Lía salió ${letra}${i + 6} ` : `Ayer Lía salió ${letra}${i + 6}.`;
  });
  return {
    id: id(n), forma: letra, version: "v1", respuestas: { preguntas, parrafo: parrafo(letra, sinCorregir) }, posicion: 0,
    empezado: "2027-01-04T15:00:00Z", actualizado: "2027-01-04T15:42:00Z", entregado: "2027-01-04T15:42:00Z", decisiones: [], ...datos,
  };
}

// Lo que queda por revisar en el párrafo: x8 tiene dos correcciones, y con cualquiera de ellas no se sabe de los que dejó en su oración.
const DUDOSOS: Record<number, number> = { 11: 2, 29: 1 };

// Treinta entregas. Los dos últimos números se sumaron a mano: los puntos de ahora y a cuánto llega si lo escrito de otra forma está bien.
const ENTREGAS: [string, string, string, number[], number, number][] = [
  ["A", "bbbbbb", "======", [], 20, 20], ["B", "bbbbbb", "~~~~~~", [], 20, 20],
  ["A", "abbbbb", "======", [1], 18, 18], ["B", "abbbbb", "=====?", [1], 17, 18],
  ["A", "aabbbb", "====??", [1, 2], 14, 16], ["B", "aabbbb", "~~~~??", [8], 15, 17],
  ["A", "aaabbb", "===???", [1, 2, 3], 11, 14], ["B", "aaabbb", "======", [1, 2, 3, 4], 13, 13],
  ["A", "aaaabb", "??????", [5], 9, 15], ["B", "aaaabb", "??????", [1, 2, 3, 4, 5, 6, 7], 3, 9],
  ["A", "aaaaab", "=?=?=?", [6, 7], 10, 15], ["B", "aaaaab", "?=?=?=", [6, 7, 8], 9, 12],
  ["A", "aaaaaa", "======", [4], 13, 13], ["B", "aaaaaa", "??????", [1, 2, 3, 4, 5, 6, 8], 1, 7],
  ["A", "bababa", "~=~=~=", [2, 4, 6, 8], 13, 13], ["B", "bababa", "~=~=~?", [1, 3, 5, 7], 12, 13],
  ["A", "bbbaaa", "==????", [3], 12, 16], ["B", "bbbaaa", "==~???", [5], 13, 16],
  ["A", "bbbbba", "=====?", [7, 8], 16, 17], ["B", "bbbbba", "?=====", [4, 6], 16, 17],
  ["A", "abbbba", "======", [8], 17, 17], ["B", "abbbba", "======", [2, 3], 16, 16],
  ["A", "bbaabb", "~~~???", [1, 5], 13, 16], ["B", "bbaabb", "~~~~~?", [], 17, 18],
  ["A", "ababab", "?????=", [], 12, 17], ["B", "ababab", "?????~", [1], 11, 16],
  ["A", "baaaaa", "=?????", [1, 2, 3, 4], 6, 11], ["B", "baaaaa", "==????", [5, 6, 7, 8], 7, 11],
  ["A", "bbbbbb", "?=====", [5, 6], 17, 19], ["B", "bbbbbb", "=====~", [7], 19, 19],
];
const entregas = ENTREGAS.map(([letra, marcadas, escritas, sinCorregir], i) => intento(i + 1, letra, marcadas, escritas, sinCorregir));
const corregidas = entregas.map((x) => ({ forma: x.forma, correccion: corregir(x, FORMAS)! }));

describe("treinta entregas de las dos formas", () => {
  it.each(ENTREGAS.map((fila, i) => [i + 1, fila] as const))("la %i da los puntos sumados a mano", (n, [, , escritas, , puntos, hasta]) => {
    const { correccion } = corregidas[n - 1];
    expect([correccion.puntos, correccion.hasta, correccion.maximo]).toEqual([puntos, hasta, 20]);
    expect(correccion.porRevisar).toBe([...escritas].filter((x) => x === "?").length + (DUDOSOS[n] ?? 0));
    expect(correccion.otros).toEqual([]);
    expect(correccion.items.filter(({ item, acierto }) => !item.startsWith("parrafo:") && item > "e06" && acierto === false)).toEqual([]);
  });

  it("el promedio y los tramos coinciden, juntas y por separado", () => {
    // A: 201 puntos en 15 pruebas. B: 189 en 15.
    expect(resumir(corregidas)).toMatchObject({ promedio: 13, maximo: 20, barras: [2, 2, 5, 10, 11] });
    expect(resumir(corregidas.filter(({ forma: f }) => f === "A")).promedio).toBe(13.4);
    expect(resumir(corregidas.filter(({ forma: f }) => f === "B")).promedio).toBe(12.6);
  });

  it("el acierto por pregunta y por error sale por forma, y lo que falta revisar no cuenta como malo", () => {
    const { items, temas } = resumir(corregidas);
    // e07 en A: por revisar en las entregas 9, 25 y 29; en las otras 12 coincide.
    expect(items.get("A e07")).toMatchObject({ logrado: 12, posible: 12, sinSaber: 3 });
    // x1 en A: no lo corrigieron las entregas 3, 5, 7, 23 y 27.
    expect(items.get("A parrafo:x1")).toMatchObject({ logrado: 10, posible: 15, sinSaber: 0 });
    expect(temas.map(({ clave }) => clave).sort()).toEqual(["acentuacion", "coma", "pronombres", "verbo"]);
  });
});

describe("el resumen con otros puntos", () => {
  // La forma B con el párrafo de 4 puntos: medio punto por error y 16 en total.
  const formas = [forma("A"), forma("B")];
  formas[1].claves!.parrafo.puntos = 4;
  const de = (...pruebas: Intento[]) => pruebas.map((x) => ({ forma: x.forma, correccion: corregir(x, formas)! }));

  it("reparte los puntos del párrafo entre sus errores", () => {
    const [{ correccion }] = de(intento(1, "B", "bbbbbb", "======", [1, 2, 3]));
    expect([correccion.puntos, correccion.maximo]).toEqual([14.5, 16]);
    expect(correccion.items.at(-1)!.puntos).toBe(0.5);
  });

  it("el promedio y los tramos van sobre lo posible de cada prueba", () => {
    // 10 de 20 y 16 de 16: 26 de 36, que sobre 20 son 14,44. La mitad cae en el tercer tramo y todo, en el último.
    const pruebas = de(intento(1, "A", "aaaaaa", "======", [1, 2, 3, 4]), intento(2, "B", "bbbbbb", "======", []));
    expect(resumir(pruebas)).toMatchObject({ maximo: 20, promedio: 14.44, barras: [0, 0, 1, 0, 1] });
    expect(resumir(pruebas.slice(1))).toMatchObject({ maximo: 16, promedio: 16 });
    // 13 de 16 es más de cuatro quintos; sobre 20 no llegaría.
    expect(resumir(de(intento(1, "A", "bbbbbb", "======", []), intento(2, "B", "aaabbb", "======", []))).barras).toEqual([0, 0, 0, 0, 2]);
  });

  it("primero lo que más falla, y al final el tema sin nada corregido", () => {
    const f = forma("A");
    f.claves!.preguntas[11].contenido = "nexos";
    const correccion = corregir(intento(1, "A", "aaaaaa", "=====?", [4]), [f])!;
    // verbo 0 de 1, acentuacion 4 de 10, coma 7 de 7, pronombres 1 de 1 y nexos sin saber.
    expect(resumir([{ forma: "A", correccion }]).temas.map(({ clave }) => clave)).toEqual(["verbo", "acentuacion", "coma", "pronombres", "nexos"]);
  });
});

describe("respuestas escritas", () => {
  const una = (respuesta: string, clave: string[]) => {
    const f = structuredClone(FORMAS[0]);
    f.claves!.preguntas[6].clave = clave;
    const x = intento(1, "A", "bbbbbb", "======", []);
    x.respuestas.preguntas.e07 = respuesta;
    return corregir(x, [f])!.items[6];
  };

  it.each([
    ["El niño comió.", "el niño comió"], ["el niño comió", " El  niño\ncomió. "], ["él comió", "Él comió"], ["niño", "nin\u0303o"],
  ])("«%s» y «%s» son la misma", (clave, respuesta) => {
    expect(una(respuesta, ["otra", clave])).toMatchObject({ acierto: true });
  });

  it.each([
    ["tilde", "el niño comio"], ["coma", "el niño, comió"], ["mayúscula en medio", "el Niño comió"], ["puntos suspensivos", "el niño comió..."], ["otra palabra", "el niño cenó"], ["vacía", " "],
    ["juntas", "elniño comió"],
  ])("con otra %s queda por revisar, nunca mal", (_, respuesta) => {
    expect(una(respuesta, ["El niño comió."])).toMatchObject({ acierto: null });
  });
});

describe("lo que decide una persona", () => {
  const decision = (item: string, acierto: boolean) => ({ item, acierto, cuando: "2027-01-04T18:00:00Z", quien: "Equipo" });

  it("manda sobre el programa y deja de ser provisional cuando no falta nada", () => {
    // Entrega 5: 14 puntos, dos escritas por revisar y los errores 1 y 2 sin corregir.
    const decisiones = [decision("e11", true), decision("e12", false), decision("e07", false),
      ...Array.from({ length: 8 }, (_, i) => decision(`parrafo:x${i + 1}`, i !== 0))];
    const c = corregir({ ...entregas[4], decisiones }, FORMAS)!;
    // 4 de marcar + e08, e09, e10 y e11 + 7 del párrafo.
    expect([c.puntos, c.hasta, c.porRevisar]).toEqual([15, 15, 0]);
  });

  it("no cambia lo que escribió el alumno ni las de marcar", () => {
    const antes = structuredClone(entregas[4]);
    const c = corregir({ ...entregas[4], decisiones: [decision("e01", true)] }, FORMAS)!;
    expect(c.items[0].acierto).toBe(false);
    expect(entregas[4]).toEqual(antes);
  });

  it("no corrige sin entregar ni con las claves de otra versión", () => {
    expect(corregir({ ...entregas[0], entregado: null }, FORMAS)).toBeNull();
    expect(corregir({ ...entregas[0], version: "v2" }, FORMAS)).toBeNull();
    expect(corregir(entregas[0], [forma("A", false)])).toBeNull();
  });
});

describe("párrafo", () => {
  const { texto } = PARRAFOS.A;
  const revisar = (escrito: string, original = texto, lista = errores("A")) => revisarParrafo(original, escrito, lista);
  const uno = (original: string, escrito: string, fragmento: string, ...correccion: string[]) => {
    const { propuestas, otros } = revisar(escrito, original, [{ id: "x", contenido: "c", fragmento, correccion }]);
    return [propuestas.x, otros.length];
  };

  it("sin tocar, no corrigió ninguno; con todo bien, los corrigió todos aunque cambie los espacios", () => {
    expect(new Set(Object.values(revisar(texto).propuestas))).toEqual(new Set([false]));
    const { propuestas, otros } = revisar(parrafo("A", []).replaceAll(". ", ".\n\n"));
    expect(new Set(Object.values(propuestas))).toEqual(new Set([true]));
    expect(otros).toEqual([]);
  });

  it("señala lo que estaba bien y cambió, sin quitarle los errores que sí corrigió", () => {
    const { propuestas, otros, tramos } = revisar(parrafo("A", [1]).replace("nadie", "nadien").replace("tarde,", "tarde"));
    expect(propuestas).toMatchObject({ x1: false, x2: true, x5: true, x8: true });
    // El mismo error, sin corregir, en la oración donde cambió otra cosa: no se sabe.
    expect(revisar(parrafo("A", [1, 4]).replace("nadie", "nadien")).propuestas).toMatchObject({ x1: false, x4: null });
    expect(otros).toEqual([{ antes: "nadie", ahora: "nadien" }, { antes: ",", ahora: "" }]);
    expect(tramos.filter(({ otro }) => otro).map(({ tipo }) => tipo)).toEqual(["quitado", "puesto", "quitado"]);
  });

  it("con los cambios marcados se lee entero lo que escribió", () => {
    const escrito = parrafo("A", [2, 5]).replace("nadie", "ninguno");
    expect(revisar(escrito).tramos.filter(({ tipo }) => tipo !== "quitado").map((x) => x.texto).join("").replace(/\s+/g, " ")).toBe(escrito);
  });

  it.each([
    ["la segunda corrección aceptada", "La casa que vivo.", "La casa donde vivo.", "casa que vivo", ["casa en la que vivo", "casa donde vivo"], [true, 0]],
    ["otra corrección, que decide una persona", "La casa que vivo.", "La casa cual vivo.", "casa que vivo", ["casa en la que vivo"], [null, 0]],
    ["la coma en otro sitio", "Ayer vino pero no comió.", "Ayer, vino pero no comió.", "vino pero", ["vino, pero"], [null, 1]],
    ["la coma y además una palabra dañada", "Ayer vino pero no comió.", "Ayer bino, pero no comió.", "vino pero", ["vino, pero"], [null, 1]],
    ["una palabra que se separa", "Hablo sobretodo de ti.", "Hablo sobre todo de ti.", "sobretodo", ["sobre todo"], [true, 0]],
    ["dos palabras que se juntan", "Debe a ver pan.", "Debe haber pan.", "a ver", ["haber"], [true, 0]],
    ["la corrección empieza con el signo", "Vino pero no comió.", "Vino, pero no comió.", "pero", [", pero"], [true, 0]],
    ["una coma puesta al lado, de otro error", "Sin embargo arbol cayó.", "Sin embargo, arbol cayó.", "arbol", ["árbol"], [null, 1]],
    ["el fragmento dentro de otra palabra no cuenta", "La arboleda y el arbol.", "La arboleda y el árbol.", "arbol", ["árbol"], [true, 0]],
    ["un fragmento repetido que cambió una sola vez", "El si y el si.", "El sí y el si.", "si", ["sí"], [null, 0]],
    ["una corrección que solo mueve espacios", "Uno .Dos", "Uno. Dos", "Uno .", ["Uno."], [null, 0]],
    ["lo arregló fuera del fragmento", "Los niños juega. Todo bien.", "El niño juega. Todo bien.", "juega", ["juegan"], [null, 2]],
    ["quitó una palabra de su oración", "Ayer los niños juega.", "Los niños juega.", "juega", ["juegan"], [null, 2]],
    ["juntó su oración con la anterior", "Llegó tarde. El arbol cayó.", "Llegó tarde, el arbol cayó.", "arbol", ["árbol"], [null, 2]],
    ["agregó algo al empezar su oración", "Llegó tarde. Los niños juega.", "Llegó tarde. Hoy Los niños juega.", "juega", ["juegan"], [null, 1]],
    ["cambió algo en otra oración", "Los niños juega. Todo bien.", "Los niños juega. Todo mal.", "juega", ["juegan"], [false, 1]],
    ["el punto de un número no separa oraciones", "Los 3.500 niños juega.", "Los 4.500 niños juega.", "juega", ["juegan"], [null, 1]],
    ["la primera palabra", "arbol", "árbol", "arbol", ["árbol"], [true, 0]],
    ["algo que falta al empezar", "Vino Ana con pan y queso.", "Ayer Vino Ana con pan y queso.", "Vino", ["Ayer Vino"], [true, 0]],
    ["el punto que falta al final", "Vino Ana", "Vino Ana.", "Ana", ["Ana."], [true, 0]],
    ["otro signo al final", "Vino Ana", "Vino Ana!", "Ana", ["Ana."], [null, 0]],
    ["borró todo", "El arbol.", "", "arbol", ["árbol"], [false, 2]],
    ["quitó la coma que sobraba", "Mi hermano mayor, compró pan.", "Mi hermano mayor compró pan.", "mayor, compró", ["mayor compró"], [true, 0]],
    ["puso otra palabra en lugar de esa coma", "Mi hermano mayor, compró pan.", "Mi hermano mayor y compró pan.", "mayor, compró", ["mayor compró"], [null, 1]],
    ["quitó lo que sobraba y puso una coma", "Pienso de que vino.", "Pienso, que vino.", "Pienso de que", ["Pienso que"], [null, 1]],
    ["cambió la palabra de al lado", "Los niños juega.", "El niño juegan.", "juega", ["juegan"], [null, 2]],
    ["cambió la que sigue a la coma", "Hay flores pero nadie vino.", "Hay flores, porque nadie vino.", "flores pero", ["flores, pero"], [null, 1]],
    ["agregó una palabra al lado", "Los niños juega.", "Los niños y yo juegan.", "juega", ["juegan"], [null, 1]],
    ["puso un signo junto a la palabra corregida", "Los niños juega hoy.", "Los niños juegan, hoy.", "juega", ["juegan"], [true, 1]],
    ["cambió el sujeto en la oración anterior", "Vino mi primo. Trajeron pan.", "Vinieron mis primos. Trajeron pan.", "Trajeron", ["Trajo"], [null, 3]],
    ["una abreviatura no termina la oración", "Los hijo de la Sra. Díaz juega.", "Los hijo de la Sra. Díaz jugaban.", "Los hijo", ["Los hijos"], [null, 1]],
    ["unos puntos suspensivos tampoco", "Los hijo... Bueno, juega.", "Los hijo... Bueno, juegan.", "Los hijo", ["Los hijos"], [null, 1]],
    ["cambió solo el signo que separa las oraciones", "Vino mi primo. Ana llegaron.", "Vino mi primo, Ana llegaron.", "llegaron", ["llegó"], [null, 1]],
    ["dejó solo la palabra corregida de su oración", "Todo iba bien. Hubieron flores.", "Todo iba bien. Hubo.", "Hubieron", ["Hubo"], [null, 1]],
    // Qué termina una oración: un cambio dos oraciones antes ya no hace dudar.
    ["un punto antes de minúscula no la termina", "Compró 3 uds. grandes ayer. Los niños juega.", "Vendió 3 uds. grandes ayer. Los niños juega.", "juega", ["juegan"], [null, 1]],
    ["«etc.» tampoco", "Trajo pan, queso, etc. Juan cenó. Los niños juega.", "Llevó pan, queso, etc. Juan cenó. Los niños juega.", "juega", ["juegan"], [null, 1]],
    ["ni un punto sin espacio", "Entró a eduka.Pe ayer. Los niños juega.", "Salió a eduka.Pe ayer. Los niños juega.", "juega", ["juegan"], [null, 1]],
    ["antes de una pregunta sí", "Vino tarde. ¿Cenó bien? Los niños juega.", "Llegó tarde. ¿Cenó bien? Los niños juega.", "juega", ["juegan"], [false, 1]],
    // Hasta dónde se mira alrededor de lo corregido.
    ["cambió el final de la oración anterior", "Vino mi primo. Hubieron flores.", "Vino mi hermano. Hubo flores.", "Hubieron", ["Hubo"], [true, 1]],
    ["cambió una palabra lejana de su oración", "Ayer Ana y los niños juega.", "Hoy Ana y los niños juegan.", "juega", ["juegan"], [true, 1]],
    ["cambió otra palabra del fragmento, a la izquierda", "Ayer los niños juega.", "Ayer unos niños juegan.", "los niños juega", ["los niños juegan"], [null, 1]],
    ["cambió otra palabra del fragmento, a la derecha", "Ayer juega los niños bien.", "Ayer juegan los perros bien.", "juega los niños", ["juegan los niños"], [null, 1]],
    // Qué cuenta como borrado.
    ["de su oración dejó solo una palabra corta", "Vino Ana con pan. Los niños juega. Todo bien.", "Vino Ana con pan. Los. Todo bien.", "juega", ["juegan"], [null, 1]],
    ["escribió otra cosa con una palabra larga de su oración", "Los niños juega en el patio de mi casa.", "Quiero niños.", "juega", ["juegan"], [null, 7]],
    ["escribió otra cosa con una palabra corta del fragmento", "La casa que vivo estaba vacia ayer por la tarde.", "Digo que no.", "casa que vivo", ["casa donde vivo"], [null, 7]],
    ["agregó cinco palabras y una coma en otra oración", "Los niños juega. Todo iba muy bien.", "Los niños juega. Todo iba muy bien, en casa de mi tía.", "juega", ["juegan"], [false, 1]],
    ["una corrección que agrega muchas palabras", "Vino Ana.", "Vino Ana con mi primo y mi hermano menor.", "Ana", ["Ana con mi primo y mi hermano menor"], [true, 0]],
  ] as const)("%s", (_, original, escrito, fragmento, correccion, esperado) => {
    expect(uno(original, escrito, fragmento, ...correccion)).toEqual(esperado);
  });

  it("si lo cambió de otra forma, tampoco se sabe de los demás errores de su oración", () => {
    const lista = [["Los niño", ["Los niños"]], ["juega", ["juegan"]]].map(([fragmento, correccion], i) =>
      ({ id: `x${i}`, contenido: "c", fragmento, correccion }) as ErrorParrafo);
    expect(revisar("El niño juega.", "Los niño juega.", lista).propuestas).toEqual({ x0: null, x1: null });
    expect(revisar("Los niños juega.", "Los niño juega.", lista).propuestas).toEqual({ x0: true, x1: false });
    // Con varias correcciones, «El niño» también está en la clave, pero entonces «juega» ya estaba bien.
    const varias = [{ ...lista[0], correccion: ["Los niños", "El niño"] }, lista[1]];
    expect(revisar("El niño juega.", "Los niño juega.", varias).propuestas).toEqual({ x0: true, x1: null });
    expect(revisar("El niño juegan.", "Los niño juega.", varias).propuestas).toEqual({ x0: true, x1: null });
    expect(revisar("Los niños juegan.", "Los niño juega.", varias).propuestas).toEqual({ x0: true, x1: true });
  });

  describe("claves que quitan algo", () => {
    const original = "Pienso de que vendra. Mi hermano mayor, compró pan. Los niños juega.";
    const lista = [["Pienso de que", "Pienso que"], ["vendra", "vendrá"], ["mayor, compró", "mayor compró"], ["juega", "juegan"]].map(([fragmento, correccion], i) =>
      ({ id: `x${i}`, contenido: "c", fragmento, correccion: [correccion] }));

    it.each([
      ["x", [false, false, false, false]], ["No sé hacer esto", [false, false, false, false]], ["", [false, false, false, false]],
      ["Pienso que vendrá.", [true, true, false, false]], ["Mi hermano mayor compró pan.", [false, false, true, false]],
      // Lo que borró pudo pasar a otra oración.
      ["Pienso que vendrá con pan mi hermano mayor.", [true, true, null, null]],
      ["Pienso que vendrá. Mi hermano mayor compró pan. Los niños juegan.", [true, true, true, true]],
    ])("«%s»", (escrito, esperado) => {
      expect(Object.values(revisar(escrito, original, lista).propuestas)).toEqual(esperado);
    });
  });

  describe("una entrega larga que no se puede seguir palabra por palabra", () => {
    const [bien, sinTocar] = [parrafo("A", []), Array(8).fill(false)];
    const [primera, segunda] = bien.split(/(?<=\.) /);
    it.each([
      ["reescrita entera, aunque quede bien", "En poco tiempo aquella planta alcanzó gran altura. Sus flores pasaron inadvertidas. Mis amigos se retrasaron y ya no había gente en mi hogar.", Array(8).fill(null)],
      ["el original y debajo la versión corregida", `${texto}\n\n${bien}`, Array(8).fill(null)],
      ["la versión corregida y debajo el original", `${bien}\n\n${texto}`, Array(8).fill(null)],
      ["el original y debajo solo una parte corregida", `${texto}\n\n${primera} ${segunda}`, Array(8).fill(null)],
      ["el original y debajo una sola oración corregida", `${texto} Hubo muchas flores, pero nadie las vio.`, Array(8).fill(null)],
      // Solo queda la duda de siempre, en la oración que cortó.
      ["a medias: copia bien la mitad y se queda ahí", "El árbol creció rápido. Hubo muchas flores, pero nadie las vio. Ana, Luis y Rosa", [true, true, true, true, true, true, null, null]],
      ["corta y de otra cosa", "No sé hacer esto", sinTocar], ["una letra", "x", sinTocar], ["vacía", "", sinTocar],
    ])("%s", (_, escrito, esperado) => {
      expect(Object.values(revisar(escrito).propuestas)).toEqual(esperado);
    });

    it("en un párrafo largo, pegar debajo solo una parte corregida tampoco da «No lo corrigió»", () => {
      const relleno = " Mis primos caminan cada tarde por el parque y conversan con sus vecinos.".repeat(9);
      for (const parte of [bien, `${primera} ${segunda}`, segunda]) {
        expect(Object.values(revisar(`${texto}${relleno}\n\n${parte}`, texto + relleno).propuestas)).toEqual(Array(8).fill(null));
      }
    });
  });

  it("compara un párrafo del tamaño máximo en poco tiempo", () => {
    const largo = texto.repeat(44).slice(0, 6000);
    // La mejor de tres, para que no dependa de lo ocupada que esté la computadora. Suele tardar unos 40 ms.
    const tiempos = [1, 2, 3].map(() => {
      const inicio = performance.now();
      revisar(largo.replaceAll("nadie", "alguien"), largo);
      return performance.now() - inicio;
    });
    expect(Math.min(...tiempos)).toBeLessThan(200);
  });
});

const persona = (n: number, datos: Record<string, unknown> = {}) => ({
  numero: n, nombre: `Nombre Real ${n}`, correo: `alumno${n}@alumnos.example`, inscrito: true, ingreso: true, ensayo: false, intento: null, ...datos,
});
const enCurso = { ...intento(90, "A", "bb", "", []), entregado: null, posicion: 3 };

describe("cómo va la clase", () => {
  const personas = [persona(1, { intento: entregas[0] }), persona(2, { intento: enCurso }), persona(3), persona(4, { ingreso: false }),
    persona(5, { inscrito: false, intento: entregas[1] })].map((p) => ({ ...p, etiqueta: p.nombre })) as Persona[];

  it("cuenta a cada quien una vez", () => {
    expect(conteos(personas)).toEqual({ inscritos: 4, empezaron: 3, entregaron: 2, faltan: 3 });
    // Quien no está en la lista no falta, aunque no haya entregado.
    expect(conteos([...personas, { ...personas[1], inscrito: false }])).toEqual({ inscritos: 4, empezaron: 4, entregaron: 2, faltan: 3 });
    expect(personas.map(situacion)).toEqual(["entrego", "curso", "ingreso", "falta", "entrego"]);
  });

  it("dice por dónde va", () => {
    expect([0, 3, 13, 14].map((posicion) => avance({ ...enCurso, posicion }, FORMAS[0]))).toEqual([
      "En las instrucciones · respondió 2 de 12", "En la pregunta 3 · respondió 2 de 12", "En el párrafo · respondió 2 de 12", "Por entregar · respondió 2 de 12",
    ]);
  });
});

beforeEach(() => {
  equipo = true;
  falla = null;
  galleta = undefined;
  pedidas = [];
  alumnos = [];
  recibidos = [];
  revalidar.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => {});
  base = {
    activa: true, formas: FORMAS,
    personas: [
      ...entregas.map((x, i) => persona(i + 1, { intento: x })), persona(31, { intento: enCurso }),
      persona(32, { numero: null, nombre: null, ingreso: false }), persona(33, { ensayo: true, inscrito: false, intento: intento(91, "B", "aaaaaa", "======", []) }),
    ],
  };
});

async function pintar(parametros: Record<string, string> = {}) {
  const { default: Diagnostico } = await import("@/app/desarrollador/diagnostico/page");
  const Pagina = () => Diagnostico({ searchParams: Promise.resolve(parametros) }) as unknown as ReactNode;
  const { prelude } = await prerenderToNodeStream(h(Pagina), { onError: (error) => { throw error; } });
  let html = "";
  for await (const parte of prelude) html += parte;
  return html.replaceAll("<!-- -->", "");
}

describe("la página", () => {
  it("quien no es del equipo vuelve al inicio sin leer nada", async () => {
    equipo = false;
    const { default: Diagnostico } = await import("@/app/desarrollador/diagnostico/page");
    await expect(Diagnostico({ searchParams: Promise.resolve({}) })).rejects.toThrow("redirect /");
    expect(pedidas.map(([nombre]) => nombre)).toEqual(["es_equipo"]);
  });

  it("el resumen cuenta a los alumnos y deja fuera los ensayos", async () => {
    const html = await pintar();
    for (const [nombre, n] of [["Inscritos", 32], ["Empezaron", 31], ["Entregaron", 30], ["Faltan", 2]]) {
      expect(html).toMatch(new RegExp(`${nombre}</dt><dd[^>]*>${n}</dd>`));
    }
    expect(html).toContain("promedio de 20, en 30 pruebas");
    expect(html).toContain("Provisional");
    expect(html).toContain("Consigna A-e01");
    expect(html).toContain("arbol → árbol");
    expect(html).not.toContain("Faltan las claves");
    const soloB = await pintar({ forma: "B" });
    expect(soloB).toContain("en 15 pruebas");
    expect(soloB).not.toContain("Consigna A-e01");
    expect(await pintar({ ensayos: "1" })).toContain("en 1 prueba<");
  });

  it("sin claves dice cómo cargarlas y lo demás se ve", async () => {
    base = { ...(base as object), formas: [forma("A", false), forma("B", false)] };
    const html = await pintar();
    expect(html).toContain("--solo-claves");
    expect(html).toContain("la forma A (versión v1) ni de la forma B (versión v1)");
    expect(html).toMatch(/Entregaron<\/dt><dd[^>]*>30/);
    expect(await pintar({ vista: "alumnos" })).toContain("Sin claves");
    const alumno = await pintar({ alumno: id(5) });
    expect(alumno).toContain("Ayer, Lía salió A6.");
    expect(alumno).not.toMatch(/Correctas?: |Por revisar</);
  });

  it("si alguien dio otra versión, lo dice", async () => {
    base = { ...(base as object), personas: [persona(1, { intento: { ...entregas[0], version: "v0" } })] };
    expect(await pintar()).toContain("la forma A (versión v0)");
    expect(await pintar({ alumno: id(1) })).toContain("versión v0, ya no están en la base");
  });

  it("cada alumno: respuestas, claves, tiempo, cambios y botones", async () => {
    const html = await pintar({ alumno: id(5) });
    for (const parte of ["Nombre Real 5", "tardó 42 min", "14 de 20", "Provisional", "Opción uno", "Correcta: </span><b>Opción dos", "Porque e01", "Ayer Lía salió A10.",
      "No coincide con ninguna clave", "Lo corrigió", "Quedó igual que en el original."]) expect(html).toContain(parte);
    expect(html).not.toContain("Confirmar");
    expect(html).toMatch(/<del[^>]*>flores|<ins[^>]*>,<\/ins>/);
  });

  it("lo decidido muestra quién y cuándo, y se puede deshacer", async () => {
    const decisiones = [{ item: "e12", acierto: true, cuando: "2027-01-04T18:05:00Z", quien: "Persona del Equipo" }];
    base = { ...(base as object), personas: [persona(5, { intento: { ...entregas[4], decisiones } })] };
    const html = await pintar({ alumno: id(5) });
    expect(html).toContain("Lo decidió Persona del Equipo, 4 ene., 13:05.");
    expect(html).toContain("Deshacer");
  });

  it("cada botón guarda lo que dice", async () => {
    const visto = "2027-01-04T18:05:00Z";
    // «nadie» cambió en la oración de x4, que quedó sin corregir: no se sabe. x1 está claro, mal, y x2, bien.
    const x = { ...intento(5, "A", "bbbbbb", "?=====", [1, 4]), decisiones: [{ item: "e09", acierto: false, cuando: visto, quien: null }] };
    x.respuestas.parrafo = x.respuestas.parrafo!.replace("nadie", "nadien");
    base = { ...(base as object), personas: [persona(5, { intento: x })] };
    const html = await pintar({ alumno: id(5) });
    expect(html).toContain("El programa no pudo saberlo: decide tú.");
    expect(recibidos.every(({ intento: suyo }) => suyo === id(5))).toBe(true);
    const guardan = (item: string) => recibidos.map(({ botones }) => botones).filter((botones) => botones[0].decisiones[0].item === item)
      .flatMap((botones) => botones.map(({ texto, decisiones }) => [texto, decisiones]));
    const una = (item: string, acierto: boolean | null, vio: string | null = null) => [{ item, acierto, visto: vio }];
    expect(guardan("e07")).toEqual([["Correcta", una("e07", true)], ["Incorrecta", una("e07", false)]]);
    expect(guardan("e08")).toEqual([["Cambiar a incorrecta", una("e08", false)]]);
    expect(guardan("e09")).toEqual([["Deshacer", una("e09", null, visto)]]);
    expect(guardan("parrafo:x1")).toEqual([["Cambiar a lo corrigió", una("parrafo:x1", true)]]);
    expect(guardan("parrafo:x2")).toEqual([["Cambiar a no lo corrigió", una("parrafo:x2", false)]]);
    expect(guardan("parrafo:x4")).toEqual([["Lo corrigió", una("parrafo:x4", true)], ["No lo corrigió", una("parrafo:x4", false)]]);
    expect(await pintar({ vista: "revisar" })).toContain("1 error por revisar");
  });

  it("sin nada por revisar el puntaje no es provisional", async () => {
    base = { ...(base as object), personas: [persona(3, { intento: entregas[2] })] };
    for (const parametros of [{}, { vista: "alumnos" }, { alumno: id(3) }] as Record<string, string>[]) {
      expect(await pintar(parametros)).not.toContain("Provisional");
    }
    expect(await pintar({ vista: "revisar" })).toContain("No hay nada por revisar.");
  });

  it("«Por revisar» junta las respuestas por pregunta", async () => {
    const html = await pintar({ vista: "revisar" });
    expect(html).toContain("Forma A, pregunta 12");
    expect(html).toContain("Ayer Lía salió A11.");
  });

  it("el nombre y el código salen de la lista, también los de quien no entra; si no se pudieron leer, el nombre de Google", async () => {
    alumnos = [{ alumno: 5, nombre: "Ana De Lista", codigo: "20270005", correo: "Alumno5@alumnos.example" }, { alumno: 6, nombre: null, codigo: "20270006", correo: "alumno6@alumnos.example" },
      // Dos que no entran: ninguno tiene número, así que cada uno se busca por su correo.
      { alumno: null, nombre: "Carla De Lista", codigo: "20270033", correo: "alumno33@alumnos.example" }, { alumno: null, nombre: "Beto De Lista", codigo: "20270032", correo: "alumno32@alumnos.example" }];
    const html = (await pintar({ vista: "alumnos" })).replaceAll("\u00a0", " ");
    for (const parte of ["Ana De Lista · 20270005<", "Beto De Lista · 20270032<", "alumno6@alumnos.example · 20270006<", "Nombre Real 7<"]) expect(html).toContain(parte);
    expect(html).not.toMatch(/Nombre Real [56]</);
    // Sin nombre ya sale el correo: no se repite debajo.
    expect(html.match(/alumno6@/g)).toHaveLength(1);
    expect(await pintar({ alumno: id(5) })).toContain("Ana De Lista");
    alumnos = null;
    expect(await pintar({ vista: "alumnos" })).toContain("Nombre Real 5<");
  });

  it("con los nombres ocultos no llega ninguno, ni el código, ni el correo", async () => {
    galleta = "1";
    alumnos = [{ alumno: 5, nombre: "Nombre Real 5", codigo: "20270005", correo: "alumno5@alumnos.example" }];
    for (const parametros of [{}, { vista: "alumnos" }, { vista: "revisar" }, { alumno: id(5) }] as Record<string, string>[]) {
      expect(await pintar(parametros)).not.toMatch(/Nombre Real|20270005|@/);
    }
    const html = await pintar({ vista: "alumnos" });
    expect(html).toContain("Alumno 05");
    expect(html).toContain("Inscrito sin cuenta");
    galleta = undefined;
    expect(await pintar({ vista: "alumnos" })).toContain("alumno5@alumnos.example");
  });

  it("sirve igual para la salida, y avisa si no hay prueba o falla la lectura", async () => {
    await pintar({ momento: "salida" });
    expect(pedidas).toContainEqual(["diagnostico_leer", { p_momento: "salida" }]);
    base = null;
    expect(await pintar()).toContain("Todavía no se ha cargado la prueba de entrada");
    falla = "42501";
    expect(await pintar()).toContain("falló la lectura");
  });
});

describe("decidir", () => {
  const una = [{ item: "e12", acierto: true, visto: null }];

  it("guarda, y avisa si otra persona lo cambió antes", async () => {
    const { decidir } = await import("@/app/desarrollador/diagnostico/acciones");
    expect(await decidir(id(5), una)).toBe("ok");
    expect(pedidas.at(-1)).toEqual(["diagnostico_decidir", { p_intento: id(5), p_decisiones: una }]);
    expect(revalidar).toHaveBeenCalledWith("/desarrollador/diagnostico");
    falla = "PT409";
    expect(await decidir(id(5), una)).toBe("cambio");
    falla = "P0001";
    expect(await decidir(id(5), una)).toBe("error");
  });

  it("no llega a la base si no es del equipo o los datos no tienen forma válida", async () => {
    const { decidir } = await import("@/app/desarrollador/diagnostico/acciones");
    for (const malas of [[], [{ item: "e12", acierto: "sí", visto: null }], [{ item: 1, acierto: true, visto: null }], [{ item: "e12", acierto: true, visto: "ayer" }], [null], "x"]) {
      expect(await decidir(id(5), malas as never)).toBe("error");
    }
    expect(await decidir("x", una)).toBe("error");
    equipo = false;
    expect(await decidir(id(5), una)).toBe("error");
    expect(pedidas.some(([nombre]) => nombre === "diagnostico_decidir")).toBe(false);
  });
});
