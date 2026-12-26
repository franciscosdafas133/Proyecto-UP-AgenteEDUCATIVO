// El párrafo de la prueba: qué cambió el alumno y cuáles de los errores corrigió. Sin modelos: compara palabra por palabra.
// Lo claro cuenta solo; ante la duda no responde, y lo decide una persona.

export type ErrorParrafo = { id: string; contenido: string; fragmento: string; correccion: string[] };
/** Un pedazo del texto del alumno: igual, lo que quitó o lo que puso. `otro`: cambió algo que no era uno de los errores. */
export type Tramo = { tipo: "igual" | "quitado" | "puesto"; texto: string; otro?: boolean };

/** `base`: sin tildes ni mayúsculas. Se guarda aquí porque comparar la usa miles de veces por palabra. */
type Pieza = { texto: string; espacio: string; base: string; palabra: boolean };

const PALABRA = /[\p{L}\p{N}]/u;

/** Palabras y signos sueltos. Los espacios y saltos no cuentan: ninguna corrección del párrafo es solo de espacios. */
function piezas(texto: string): Pieza[] {
  return [...texto.normalize("NFC").matchAll(/(\s*)([\p{L}\p{M}\p{N}]+|[^\s\p{L}\p{M}\p{N}])/gu)]
    .map(([, espacio, texto]) => ({ texto, espacio, base: sinTildes(texto), palabra: PALABRA.test(texto) }));
}

const sinTildes = (texto: string) => texto.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

const PONER = 4;
/** Lo que cuesta cambiar una pieza por otra. Quitar una y poner otra cuesta 8: dos palabras distintas se emparejan, una palabra y un signo no. */
function cambiar(a: Pieza, b: Pieza): number {
  if (a.texto === b.texto) return 0;
  if (a.palabra !== b.palabra) return 9;
  return a.base === b.base ? 1 : a.base.slice(0, 2) === b.base.slice(0, 2) ? 4 : 7;
}

/** Qué quedó en lugar de cada pieza del original (null: la quitó) y qué puso antes de cada una; al final, lo que puso después de la última. */
type Cambios = { queda: (Pieza | null)[]; puesto: Pieza[][] };

// shortcut: compara todas las piezas con todas; con el tope de 6000 letras son unos 40 ms, y 30 párrafos de 1600, unos 110. Si creciera, conviene comparar por oraciones.
function comparar(antes: Pieza[], ahora: Pieza[]): Cambios {
  const [n, m] = [antes.length, ahora.length];
  const costo = Array.from({ length: n + 1 }, () => new Int32Array(m + 1));
  for (let i = 0; i <= n; i += 1) {
    for (let j = 0; j <= m; j += 1) {
      if (i === 0 || j === 0) costo[i][j] = (i + j) * PONER;
      else costo[i][j] = Math.min(costo[i - 1][j - 1] + cambiar(antes[i - 1], ahora[j - 1]), costo[i - 1][j] + PONER, costo[i][j - 1] + PONER);
    }
  }
  const queda: Cambios["queda"] = Array(n).fill(null);
  const puesto: Cambios["puesto"] = Array.from({ length: n + 1 }, () => []);
  for (let i = n, j = m; i > 0 || j > 0;) {
    if (i > 0 && j > 0 && costo[i][j] === costo[i - 1][j - 1] + cambiar(antes[i - 1], ahora[j - 1])) queda[i -= 1] = ahora[j -= 1];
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
  const ahora = piezas(escrito);
  const { queda, puesto } = comparar(antes, ahora);
  // Lo que ya explica un error: `p3` es la pieza 3 y `h3`, el hueco que la precede.
  const explicado = new Set<string>();
  // De eso, lo que quedó tal como dice una clave. Cualquier otro cambio puede haber arreglado un error por otro camino.
  const correcto = new Set<string>();
  // Y lo que cambió por un error con varias correcciones: según cuál usó, los demás errores pueden dejar de serlo («Los niño juega» → «El niño juega»).
  const varias = new Set<string>();
  // Las piezas de los errores que corrigió con una que no es la primera.
  const alterno = new Set<number>();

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

  /** Solo donde es claro: tras una abreviatura («Sra. Díaz»), unos puntos suspensivos o antes de minúscula, la oración sigue. */
  const termina = (i: number) => /^[.!?]$/.test(textos[i]) && (i + 1 === antes.length
    || (antes[i + 1].espacio !== "" && /^[\p{Lu}¿¡«"“]/u.test(textos[i + 1]) && !/^(\p{Lu}.{0,4}|etc|.)$/u.test(textos[i - 1] ?? "")));
  const empieza = (i: number) => { while (i > 0 && !termina(i - 1)) i -= 1; return i; };
  const acaba = (i: number) => { while (i < antes.length && !termina(i - 1)) i += 1; return i; };

  /** Si en su oración o en la anterior hay un cambio que pudo arreglarlo de otra forma. */
  const dudosa = (inicio: number, fin: number) => {
    const ajeno = (clave: string) => !correcto.has(clave) || varias.has(clave);
    const hasta = acaba(fin);
    for (let i = empieza(Math.max(0, empieza(inicio) - 1)); i <= hasta; i += 1) {
      if (puesto[i].length > 0 && ajeno(`h${i}`)) return true;
      if (i < hasta && cambioPieza(i) && ajeno(`p${i}`)) return true;
    }
    return false;
  };

  /** Si siguen ahí las demás palabras del fragmento y la más cercana a cada lado de lo corregido, iguales o como dice otra clave. */
  const rodeado = (inicio: number, fin: number, { a, z, nuevo }: ReturnType<typeof nucleo>) => {
    const sigue = (desde: number, hasta: number) => antes.slice(desde, hasta).some(({ palabra }, i) => palabra && queda[desde + i]);
    const [desde, hasta] = [inicio + a, fin - z];
    let izquierda = desde;
    while (izquierda > 0 && (izquierda > inicio || (!sigue(izquierda, desde) && !termina(izquierda - 1)))) izquierda -= 1;
    let derecha = hasta;
    while (derecha < antes.length && (derecha < fin || (!sigue(hasta, derecha) && !termina(derecha - 1)))) derecha += 1;
    // Un signo de más o de menos al lado no daña una palabra corregida, pero sí una coma puesta o algo que había que quitar.
    const importa = ({ palabra }: Pieza) => palabra || !nuevo.some((texto) => PALABRA.test(texto));
    for (let i = izquierda; i <= derecha; i += 1) {
      const alLado = (i > izquierda || i === desde) && (i < derecha || i === hasta);
      if (alLado && !correcto.has(`h${i}`) && puesto[i].some(importa)) return false;
      if (i === derecha) break;
      if (cambioPieza(i) && !correcto.has(`p${i}`) && importa(antes[i])) return false;
      if (alterno.has(i) && (i < inicio || i >= fin)) return false;
    }
    return true;
  };

  const revisados = errores.map(({ id, fragmento, correccion }) => {
    const buscado = piezas(fragmento).map(({ texto }) => texto);
    const correcciones = correccion.map((texto) => piezas(texto).map((pieza) => pieza.texto));
    const nucleos = correcciones.map((c) => nucleo(buscado, c));
    const sitios = lugares(textos, buscado);
    const usados: { inicio: number; cambio: ReturnType<typeof nucleo> }[] = [];
    const vistos = sitios.map((inicio): boolean | null => {
      const fin = inicio + buscado.length;
      for (const cambio of nucleos) {
        const usado = corregido(inicio, fin, cambio);
        if (!usado) continue;
        usado.forEach((clave) => { explicado.add(clave); correcto.add(clave); if (nucleos.length > 1) varias.add(clave); });
        if (cambio !== nucleos[0]) for (let i = inicio; i < fin; i += 1) alterno.add(i);
        usados.push({ inicio, cambio });
        return true;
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
    return { id, visto: claro ? vistos[0] ?? null : null, sitios, usados, largo: buscado.length };
  });

  /** La palabra sigue ahí: igual, salvo tildes o mayúsculas, o como dice una clave. */
  const conserva = (i: number) => !!queda[i]?.palabra && (queda[i]!.base === antes[i].base || correcto.has(`p${i}`));
  const indices = antes.map((_, i) => i);
  const palabras = antes.filter(({ palabra }) => palabra).length;
  /** Borró casi todo o escribió otra cosa. */
  const perdido = indices.filter(conserva).length < palabras / 4;
  /** Lo reescribió con otras palabras, o pegó su versión junto al original: palabra por palabra no se sabe qué corrigió. */
  // shortcut: si junto al original pegó solo una oración de menos de 6 palabras, no se nota. Ninguna corrección agrega tantas seguidas.
  const pegado = puesto.some((nuevas, i) => !correcto.has(`h${i}`) && nuevas.filter(({ palabra }) => palabra).length >= 6);
  const ilegible = pegado || (perdido && ahora.filter(({ palabra }) => palabra).length >= palabras / 2);
  const agrego = puesto.some((nuevas, i) => !correcto.has(`h${i}`) && nuevas.some(({ palabra }) => palabra))
    || indices.some((i) => queda[i]?.palabra && !conserva(i));
  /** Si de su oración no queda nada que revisar. En un texto de otra cosa, un «el» o un «que» coinciden por casualidad. */
  const borrada = (inicio: number, fin: number) => (perdido || !agrego)
    && indices.slice(empieza(inicio), acaba(fin)).filter(conserva).every((i) => perdido && antes[i].base.length <= 3 && (i < inicio || i >= fin));

  // Se decide al final, cuando ya se sabe qué cambios explica cada error.
  const propuestas = Object.fromEntries(revisados.map(({ id, visto, sitios, usados, largo }) => {
    if (ilegible) return [id, null];
    if (visto && usados.every(({ inicio, cambio }) => rodeado(inicio, inicio + largo, cambio))) return [id, true];
    if (visto === false && !sitios.some((inicio) => dudosa(inicio, inicio + largo))) return [id, false];
    return [id, sitios.length > 0 && sitios.every((inicio) => borrada(inicio, inicio + largo)) ? false : null];
  }));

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
