// El párrafo de la prueba: qué cambió el alumno y cuáles de los errores corrigió. Sin modelos: compara palabra por palabra.
// Propone; una persona lo confirma. Ante la duda no propone nada.

export type ErrorParrafo = { id: string; contenido: string; fragmento: string; correccion: string[] };
/** Un pedazo del texto del alumno: igual, lo que quitó o lo que puso. `otro`: cambió algo que no era uno de los errores. */
export type Tramo = { tipo: "igual" | "quitado" | "puesto"; texto: string; otro?: boolean };

type Pieza = { texto: string; espacio: string };

/** Palabras y signos sueltos. Los espacios y saltos no cuentan: ninguna corrección del párrafo es solo de espacios. */
function piezas(texto: string): Pieza[] {
  return [...texto.normalize("NFC").matchAll(/(\s*)([\p{L}\p{M}\p{N}]+|[^\s\p{L}\p{M}\p{N}])/gu)]
    .map(([, espacio, pieza]) => ({ texto: pieza, espacio }));
}

const sinTildes = (texto: string) => texto.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const esPalabra = (texto: string) => /[\p{L}\p{N}]/u.test(texto);

const PONER = 4;
/** Lo que cuesta cambiar una pieza por otra. Quitar una y poner otra cuesta 8: dos palabras distintas se emparejan, una palabra y un signo no. */
function cambiar(a: string, b: string): number {
  if (a === b) return 0;
  if (esPalabra(a) !== esPalabra(b)) return 9;
  const [x, y] = [sinTildes(a), sinTildes(b)];
  return x === y ? 1 : x.slice(0, 2) === y.slice(0, 2) ? 4 : 7;
}

/** Qué quedó en lugar de cada pieza del original (null: la quitó) y qué puso antes de cada una; al final, lo que puso después de la última. */
type Cambios = { queda: (Pieza | null)[]; puesto: Pieza[][] };

// shortcut: compara todas las piezas con todas; con el tope de 6000 letras son unos 10 ms. Si creciera, conviene comparar por oraciones.
function comparar(antes: Pieza[], ahora: Pieza[]): Cambios {
  const [n, m] = [antes.length, ahora.length];
  const costo = Array.from({ length: n + 1 }, () => new Int32Array(m + 1));
  for (let i = 0; i <= n; i += 1) {
    for (let j = 0; j <= m; j += 1) {
      if (i === 0 || j === 0) costo[i][j] = (i + j) * PONER;
      else costo[i][j] = Math.min(costo[i - 1][j - 1] + cambiar(antes[i - 1].texto, ahora[j - 1].texto), costo[i - 1][j] + PONER, costo[i][j - 1] + PONER);
    }
  }
  const queda: Cambios["queda"] = Array(n).fill(null);
  const puesto: Cambios["puesto"] = Array.from({ length: n + 1 }, () => []);
  for (let i = n, j = m; i > 0 || j > 0;) {
    if (i > 0 && j > 0 && costo[i][j] === costo[i - 1][j - 1] + cambiar(antes[i - 1].texto, ahora[j - 1].texto)) queda[i -= 1] = ahora[j -= 1];
    else if (j > 0 && costo[i][j] === costo[i][j - 1] + PONER) puesto[i].unshift(ahora[j -= 1]);
    else i -= 1;
  }
  return { queda, puesto };
}

const iguales = (a: string[], b: string[]) => a.length === b.length && a.every((texto, i) => texto === b[i]);

/** Dónde aparece el fragmento, por palabras enteras. */
function lugares(original: string[], fragmento: string[]): number[] {
  return original.flatMap((_, i) => fragmento.length > 0 && iguales(original.slice(i, i + fragmento.length), fragmento) ? [i] : []);
}

/** Lo que la corrección cambia dentro del fragmento: cuántas piezas quedan igual al inicio y al final, y qué va en medio. */
function nucleo(fragmento: string[], correccion: string[]) {
  let a = 0;
  while (a < fragmento.length && a < correccion.length && fragmento[a] === correccion[a]) a += 1;
  let z = 0;
  while (z < Math.min(fragmento.length, correccion.length) - a && fragmento.at(-1 - z) === correccion.at(-1 - z)) z += 1;
  return { a, z, nuevo: correccion.slice(a, correccion.length - z), agrega: correccion.length > fragmento.length };
}

export function revisarParrafo(original: string, escrito: string, errores: ErrorParrafo[]): {
  /** Por error: lo corrigió, lo dejó igual o no se puede saber. */
  propuestas: Record<string, boolean | null>;
  tramos: Tramo[];
  /** Cambios fuera de los errores: puede haber dañado algo que estaba bien. */
  otros: { antes: string; ahora: string }[];
} {
  const antes = piezas(original);
  const textos = antes.map(({ texto }) => texto);
  const { queda, puesto } = comparar(antes, piezas(escrito));
  // Lo que ya explica un error: `p3` es la pieza 3 y `h3`, el hueco que la precede.
  const explicado = new Set<string>();

  const cambioPieza = (i: number) => queda[i]?.texto !== textos[i];
  const dentro = (desde: number, hasta: number) => {
    const claves: string[] = [];
    const salida: string[] = [];
    for (let i = desde; i < hasta; i += 1) {
      if (i > desde) { claves.push(`h${i}`); salida.push(...puesto[i].map(({ texto }) => texto)); }
      claves.push(`p${i}`);
      if (queda[i]) salida.push(queda[i]!.texto);
    }
    return { claves, salida };
  };

  /** Las piezas y los huecos que usó para dejar esta corrección, o null si no quedó así. */
  const corregido = (inicio: number, fin: number, { a, z, nuevo }: ReturnType<typeof nucleo>): string[] | null => {
    const [desde, hasta] = [inicio + a, fin - z];
    const hueco = (i: number) => puesto[i].map(({ texto }) => texto);
    if (desde === hasta) return iguales(hueco(desde), nuevo) ? [`h${desde}`] : null;
    // Lo nuevo puede haber caído en el hueco de al lado; si no, ese hueco es de otro cambio.
    const { claves, salida } = dentro(desde, hasta);
    for (const [izquierda, derecha] of [[false, false], [true, false], [false, true], [true, true]]) {
      if (iguales([...(izquierda ? hueco(desde) : []), ...salida, ...(derecha ? hueco(hasta) : [])], nuevo)) {
        return [...(izquierda ? [`h${desde}`] : []), ...claves, ...(derecha ? [`h${hasta}`] : [])];
      }
    }
    return null;
  };

  const propuestas: Record<string, boolean | null> = {};
  for (const { id, fragmento, correccion } of errores) {
    const buscado = piezas(fragmento).map(({ texto }) => texto);
    const correcciones = correccion.map((texto) => piezas(texto).map((pieza) => pieza.texto));
    const nucleos = correcciones.map((c) => nucleo(buscado, c));
    const vistos = lugares(textos, buscado).map((inicio): boolean | null => {
      const fin = inicio + buscado.length;
      for (const cambio of nucleos) {
        const usado = corregido(inicio, fin, cambio);
        if (usado) { usado.forEach((clave) => explicado.add(clave)); return true; }
      }
      const { claves, salida } = dentro(inicio, fin);
      // Los huecos de los lados solo son de este error si su corrección agrega algo ahí.
      const bordes = [...(nucleos.some(({ a, agrega }) => agrega && a === 0) ? [inicio] : []), ...(nucleos.some(({ z, agrega }) => agrega && z === 0) ? [fin] : [])]
        .filter((i) => puesto[i].length > 0);
      if (iguales(salida, buscado) && bordes.length === 0) return false;
      [...claves, ...bordes.map((i) => `h${i}`)].forEach((clave) => explicado.add(clave));
      return null;
    });
    // Si el fragmento se repite y no quedó igual en todos sus sitios, no se sabe cuál era el error. Y si la corrección solo
    // cambia espacios, aquí no se nota.
    const claro = vistos.every((visto) => visto === vistos[0]) && !correcciones.some((c) => iguales(c, buscado));
    propuestas[id] = claro ? vistos[0] ?? null : null;
  }

  const tramos: Tramo[] = [];
  const otros: { antes: string; ahora: string }[] = [];
  const poner = (tipo: Tramo["tipo"], pieza: Pieza, otro = false) => {
    const ultimo = tramos.at(-1);
    if (ultimo?.tipo === tipo && !!ultimo.otro === otro) ultimo.texto += pieza.espacio + pieza.texto;
    else tramos.push({ tipo, texto: pieza.espacio + pieza.texto, ...(otro && { otro }) });
  };
  for (let i = 0; i <= antes.length; i += 1) {
    const sobra = !explicado.has(`h${i}`);
    puesto[i].forEach((pieza) => poner("puesto", pieza, sobra));
    if (sobra && puesto[i].length > 0) otros.push({ antes: "", ahora: puesto[i].map(({ texto }) => texto).join(" ") });
    if (i === antes.length) break;
    const quedo = queda[i];
    if (!cambioPieza(i)) { poner("igual", quedo!); continue; }
    const otro = !explicado.has(`p${i}`);
    poner("quitado", antes[i], otro);
    if (quedo) poner("puesto", quedo, otro);
    if (otro) otros.push({ antes: textos[i], ahora: quedo?.texto ?? "" });
  }
  return { propuestas, tramos, otros };
}
