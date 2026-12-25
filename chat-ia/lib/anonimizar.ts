const NOMBRES = [
  "ana", "luis", "maria", "maría", "jose", "josé", "juan", "carla", "pedro", "lucia", "lucía",
  "diego", "sofia", "sofía", "andres", "andrés", "camila", "miguel", "valeria", "rosa",
];

// Nombres frecuentes. Solo se usan tras «soy» en minúsculas («hola soy rodrigo»), nunca sueltos.
const NOMBRES_AMPLIO = new Set([
  ...NOMBRES.map(sinTilde),
  "rodrigo", "kevin", "fernando", "luis", "alberto", "carlos", "jorge", "javier", "daniel", "david", "jesus",
  "alejandro", "sebastian", "mateo", "santiago", "nicolas", "gabriel", "adrian", "bruno", "renzo", "piero",
  "franco", "gonzalo", "ricardo", "eduardo", "manuel", "antonio", "francisco", "raul", "victor", "oscar",
  "cesar", "hector", "julio", "mario", "martin", "pablo", "sergio", "alonso", "rafael", "joaquin", "emilio",
  "angel", "christian", "cristian", "jhon", "john", "brayan", "anthony", "jean", "paolo", "fabrizio",
  "gustavo", "hugo", "ivan", "jaime", "marco", "marcos", "omar", "percy", "walter", "william", "elvis",
  "milagros", "elena", "fiorella", "andrea", "daniela", "gabriela", "mariana", "alejandra", "fernanda",
  "paula", "natalia", "carolina", "claudia", "diana", "patricia", "veronica", "monica", "silvia", "susana",
  "teresa", "carmen", "pilar", "isabel", "julia", "laura", "lorena", "luciana", "macarena", "nicole",
  "paola", "raquel", "sandra", "tatiana", "ximena", "jimena", "yesenia", "katherine", "karen", "kiara",
  "brenda", "cynthia", "erika", "flor", "gianella", "ingrid", "jazmin", "jessica", "karina", "liliana",
  "lizbeth", "melissa", "noelia", "pamela", "rocio", "roxana", "vanessa", "valentina", "victoria",
  "zoe", "abigail", "alexandra", "angie", "antonella", "camila", "estefania", "fatima", "guadalupe",
]);

// Palabras que siguen a «soy», «atte.» o «mi amigo» sin ser nombres («soy de Lima», «soy estudiante»).
const NO_NOMBRE = new Set([
  "de", "del", "la", "las", "el", "los", "lo", "le", "les", "un", "una", "unos", "unas", "uno", "y", "e", "o", "u",
  "a", "al", "en", "con", "por", "para", "sin", "que", "como", "muy", "mas", "menos", "tan", "tu", "tus", "su",
  "sus", "mi", "mis", "yo", "me", "te", "se", "nos", "no", "si", "ya", "pero", "porque", "pues", "asi", "bien",
  "mal", "nuevo", "nueva", "nuevos", "estudiante", "estudiantes", "alumno", "alumna", "alumnos", "docente",
  "profesor", "profesora", "profe", "tutor", "tutora", "peruano", "peruana", "limeno", "limena", "estudio",
  "tengo", "quiero", "necesito", "estoy", "vivo", "tambien", "solo", "este", "esta", "ese", "esa", "todos",
  "todas", "cordiales", "gracias", "hola", "buenas", "buenos", "atentamente", "ciclo", "curso", "clase",
  "primer", "primera", "segundo", "segunda", "tercer", "fan", "bueno", "buena", "malo", "mala", "capaz",
  "parte", "uno", "otra", "otro", "quien", "quienes", "cual", "aqui", "alli", "hoy", "ayer", "mañana",
  "ingeniero", "ingeniera", "abogado", "abogada", "the", "persona", "chico", "chica", "joven", "mayor",
  "menor", "hijo", "hija", "señor", "señora", "senor", "senora", "lic", "dr", "dra", "ing", "estudiando",
]);

const CONECTORES = new Set(["de", "del", "la", "las", "los", "y"]);

// El tutor se presenta («Soy EDÜKA, tu tutor…»): su nombre no es un dato del alumno.
const NOMBRE_TUTOR = /^(?:ED[ÜU]KA|Pluma(?:\s+Acad[ée]mica)?)$/iu;

const PRESENTACION = /(?<![\p{L}\p{N}])(me\s+llamo|mi\s+nombre\s+es|soy)(?![\p{L}\p{N}])/giu;
const FIRMA = /(?<![\p{L}\p{N}])(?:atte|att|atentamente|cordialmente|saludos(?:\s+cordiales)?|firmado(?:\s+por)?|firma|un\s+abrazo)(?![\p{L}\p{N}])\.?/giu;
const RELACION = new RegExp(
  "(?<![\\p{L}\\p{N}])(?:(?:mi|mis|su|sus|tu|tus|el|la|los|las|nuestr[oa]s?)\\s+)?"
  + "(?:compañer[oa]s?|amig[oa]s?|profesor(?:a|es|as)?|profe|docente|maestr[oa]s?|mam[aá]|pap[aá]|madre|padre"
  + "|herman[oa]s?|prim[oa]s?|t[ií][oa]s?|abuel[oa]s?|novi[oa]|enamorad[oa]|espos[oa]|hij[oa]s?|vecin[oa]s?"
  + "|jef[ea]|tutora?)(?:\\s+de\\s+(?:clase|curso|aula|grupo|trabajo|cuarto))?(?![\\p{L}\\p{N}])",
  "giu",
);

const PALABRA = /^([^\S\n]+)([\p{L}][\p{L}'’-]*)/u;
const PRIMERA_PALABRA = /^(\s*)([\p{L}][\p{L}'’-]*)/u;

function sinTilde(palabra: string): string {
  return palabra.toLocaleLowerCase("es").normalize("NFD").replace(/[̀-ͯ]/g, "");
}

// «S/P», «MD», «OD»: las etiquetas del análisis sintáctico no son nombres.
const capital = (palabra: string) => /^\p{Lu}/u.test(palabra) && palabra.length > 1 && !/^\p{Lu}{1,3}$/u.test(palabra);
const noNombre = (palabra: string) => NO_NOMBRE.has(sinTilde(palabra));

/** Lee hasta seis palabras seguidas (sin puntuación) desde `inicio`. */
function leerPalabras(texto: string, inicio: number): Array<{ desde: number; hasta: number; palabra: string }> {
  const palabras: Array<{ desde: number; hasta: number; palabra: string }> = [];
  let pos = inicio;
  while (palabras.length < 6) {
    const m = (palabras.length ? PALABRA : PRIMERA_PALABRA).exec(texto.slice(pos));
    if (!m) break;
    const desde = pos + m[1].length;
    palabras.push({ desde, hasta: desde + m[2].length, palabra: m[2] });
    pos = desde + m[2].length;
  }
  return palabras;
}

/** Cuántas palabras forman un nombre propio en mayúscula («María del Pilar Rojas»). */
function nombreEnMayuscula(palabras: string[]): number {
  if (!palabras.length || !capital(palabras[0]) || noNombre(palabras[0])) return 0;
  let n = 1;
  while (n < palabras.length && n < 5) {
    const actual = palabras[n];
    if (capital(actual) && !noNombre(actual)) {
      n += 1;
      continue;
    }
    // «del Pilar», «de la Cruz»: hasta dos conectores antes de otra palabra en mayúscula.
    let k = 0;
    while (k < 2 && n + k < palabras.length && CONECTORES.has(palabras[n + k])) k += 1;
    const siguiente = palabras[n + k];
    if (!k || !siguiente || !capital(siguiente) || noNombre(siguiente)) break;
    n += k + 1;
  }
  return n;
}

/** Tras «soy» o «me llamo», también acepta nombres en minúscula («hola soy rodrigo huaman»). */
function nombrePresentado(palabras: string[], fuerte: boolean): number {
  if (!palabras.length) return 0;
  if (capital(palabras[0])) return nombreEnMayuscula(palabras);
  if (noNombre(palabras[0]) || !(fuerte || NOMBRES_AMPLIO.has(sinTilde(palabras[0])))) return 0;
  let n = 1;
  while (n < palabras.length && n < 4 && !noNombre(palabras[n])) n += 1;
  return n;
}

type Tramo = { desde: number; hasta: number };

function reemplazarTramos(texto: string, tramos: Tramo[], marca: string): string {
  let salida = texto;
  for (const { desde, hasta } of [...tramos].sort((a, b) => b.desde - a.desde)) {
    salida = salida.slice(0, desde) + marca + salida.slice(hasta);
  }
  return salida;
}

/** Busca cada pista y, si le sigue un nombre, lo marca. Las pistas no consumen el texto que sigue. */
function nombresTrasPista(texto: string, pista: RegExp, medir: (palabras: string[], pista: string) => number, separador = /^[^\S\n]*[:,]?/u): string {
  const tramos: Tramo[] = [];
  let ultimo = 0;
  for (const m of texto.matchAll(pista)) {
    const fin = m.index + m[0].length;
    if (fin < ultimo) continue;
    const sep = separador.exec(texto.slice(fin))?.[0] ?? "";
    // La primera palabra puede ir en la línea siguiente (el nombre de una firma).
    const leidas = leerPalabras(texto, fin + sep.length);
    const n = medir(leidas.map((p) => p.palabra), m[0]);
    if (!n) continue;
    const nombre = texto.slice(leidas[0].desde, leidas[n - 1].hasta);
    if (NOMBRE_TUTOR.test(nombre)) continue;
    tramos.push({ desde: leidas[0].desde, hasta: leidas[n - 1].hasta });
    ultimo = leidas[n - 1].hasta;
  }
  return reemplazarTramos(texto, tramos, "[nombre]");
}

// «Jesús María», «San Juan de Lurigancho», «Villa María del Triunfo»: son lugares, no alumnos.
const ANTES_DE_LUGAR = /(?:Jes[uú]s|San|Santa|Villa|Virgen)\s+$/u;

const CORREO_OCULTO = new RegExp(
  "(?<![\\p{L}\\p{N}._+-])([\\p{L}\\p{N}._+-]+(?:[^\\S\\n]+[\\p{L}\\p{N}._+-]+)?)"
  + "(?:\\s*[([]\\s*(?:at|arroba)\\s*[)\\]]\\s*|\\s+(?:arroba|at)\\s+|\\s+@\\s*|\\s*@\\s+)"
  + "[\\p{L}\\p{N}-]+(?:(?:\\s*[([]\\s*(?:dot|punto)\\s*[)\\]]\\s*|\\s+(?:punto|dot)\\s+|\\.)[\\p{L}\\p{N}-]+)+",
  "giu",
);

const DIRECCION = /(?<![\p{L}\p{N}])(?:[Aa]v(?:da)?\.|AV\.|[Aa]venida|[Jj]r\.|JR\.|[Jj]ir[oó]n|[Cc]alle|[Pp]sje\.|[Pp]asaje|[Uu]rb\.|[Uu]rbanizaci[oó]n)[^\S\n]+(?:(?:\p{Lu}[\p{L}'’.-]*|de|del|la|las|los|el)[^\S\n]+){1,6}(?:[Nn][º°o]?\.?[^\S\n]*)?\d{1,5}(?![\p{N}])/gu;

/**
 * `terceros: false` no busca nombres tras «mi tío», «el profesor»…: los ejemplos del manual
 * («el profesor Carranza dictará…») viven en las respuestas del tutor y en el estado de la práctica.
 */
export type OpcionesAnonimizar = { terceros?: boolean };

export function anonimizar(texto: string, { terceros = true }: OpcionesAnonimizar = {}): string {
  let salida = texto;
  // T56: el (?<!…) empieza a buscar solo al inicio de cada racha; sin él, 12 000 «.» tardaban 0,3 s.
  salida = salida.replace(/(?<![A-Z0-9._%+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[correo]");
  salida = salida.replace(CORREO_OCULTO, (todo, usuario: string) => {
    // «escribe a ana arroba…»: la palabra suelta de delante no es parte del correo.
    const [primera, ...resto] = usuario.split(/\s+/);
    return resto.length && NO_NOMBRE.has(sinTilde(primera)) ? `${todo.slice(0, todo.indexOf(primera) + primera.length)} [correo]` : "[correo]";
  });
  // Cuentas antes que celulares: un tramo de nueve cifras de la cuenta parece un celular.
  salida = salida.replace(/(?<![\p{N}-])\d{3}-\d{7,8}-\d-\d{2}(?![\p{N}-])/gu, "[cuenta]");
  salida = salida.replace(/(?<![\p{N}])\d{3}[\s-]?\d{3}[\s-]?\d{12}[\s-]?\d{2}(?![\p{N}])/gu, "[cuenta]");
  salida = salida.replace(/(?<![\p{L}\p{N}])(?:cuenta|cci)(?:\s+(?:de\s+)?(?:ahorros|corriente|interbancaria|bcp|bbva|interbank|scotiabank|es|n[º°.]*))*\s*:?\s*(\d[\d-]{9,24}\d)(?![\p{N}])/giu,
    (todo, numero: string) => todo.replace(numero, "[cuenta]"));
  salida = salida.replace(DIRECCION, "[direccion]");
  salida = nombresTrasPista(salida, PRESENTACION, (palabras, pista) => nombrePresentado(palabras, !/^soy$/i.test(pista)), /^/u);
  salida = nombresTrasPista(salida, FIRMA, nombreEnMayuscula, /^[^\S\n]*[:,.-]?/u);
  if (terceros) salida = nombresTrasPista(salida, RELACION, nombreEnMayuscula, /^[^\S\n]*,?/u);
  salida = salida.replace(
    /(?<![\p{L}\p{N}])([\p{L}][\p{L}'’-]*?)(?![\p{L}\p{N}])/gu,
    (palabra, _grupo, posicion: number, completo: string) => {
      if (!/^\p{Lu}/u.test(palabra)) return palabra;
      if (ANTES_DE_LUGAR.test(completo.slice(Math.max(0, posicion - 8), posicion))) return palabra;
      return NOMBRES.includes(palabra.toLocaleLowerCase("es")) ? "[nombre]" : palabra;
    },
  );
  salida = salida.replace(/\b(?:tel[eé]fono|fijo|celular|ll[aá]mame al)(?:\s+\p{L}+){0,4}\s*:?\s*(?:\(\s*0\d\s*\)\s*)?(?:\+?51[\s-]?)?\d(?:[\s-]?\d){6,8}\b/giu, "[telefono]");
  salida = salida.replace(/(?<!\d)\+?(?:51[\s-]?)?9(?:[\s-]?\d){8}(?!\d)/g, "[telefono]");
  salida = salida.replace(/\b(?:dni|documento)(?:\s+\p{L}+\.?){0,3}\s*:?\s*(?:n[º°.]*\s*)?\d{2}[.\s-]?\d{3}[.\s-]?\d{3}\b/giu, "[dni]");
  salida = salida.replace(/(?<![\p{L}\p{N}])000\d{6}(?![\p{L}\p{N}])/gu, "[codigo]");
  salida = salida.replace(/(?<![\p{L}\p{N}])(?:c[oó]digo)(?:\s+(?:de\s+)?(?:alumno|alumna|estudiante|universitario|up))?(?:\s+es)?\s*:?\s*\d{8,9}(?![\p{L}\p{N}])/giu,
    (todo) => todo.replace(/\d{8,9}$/, "[codigo]"));
  // Cifras sueltas: ocho son un DNI; nueve, un carné de extranjería. Ni años ni páginas llegan a tanto.
  salida = salida.replace(/(?<![\p{L}\p{N}.,/-])\d{8}(?![\p{L}\p{N}]|[.,/-]\d)/gu, "[dni]");
  salida = salida.replace(/(?<![\p{L}\p{N}.,/-])\d{9}(?![\p{L}\p{N}]|[.,/-]\d)/gu, "[documento]");
  return salida;
}

export function anonimizarDatos(valor: unknown, opciones: OpcionesAnonimizar = {}): unknown {
  if (typeof valor === "string") return anonimizar(valor, opciones);
  if (Array.isArray(valor)) return valor.map((item) => anonimizarDatos(item, opciones));
  if (valor && typeof valor === "object") {
    return Object.fromEntries(
      Object.entries(valor as Record<string, unknown>).map(([clave, item]) => [clave, anonimizarDatos(item, opciones)]),
    );
  }
  return valor;
}

export const SIN_TERCEROS: OpcionesAnonimizar = { terceros: false };

const MARCA = /(\[(?:nombre|correo|cuenta|direccion|telefono|dni|codigo|documento)\])/;

const escapar = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Un nombre corregido («García») se guarda solo mientras el alumno no lo resuelve: después queda como el fragmento. */
function corregidoSinNombre(fragmento: string, correccion: string, estado: unknown): string {
  if (estado === "pendiente" || !MARCA.test(fragmento)) return correccion;
  const nuevas = correccion.split(MARCA).filter((_, i) => i % 2 === 0).join(" ").match(/\p{Lu}[\p{L}'’-]*/gu) ?? [];
  return nuevas.some((palabra) => !fragmento.includes(palabra)) ? fragmento : correccion;
}

/**
 * La sesión del chat. El texto de una foto o un Word se lee en el motor: se guarda con el filtro de un .txt.
 * Un fragmento suelto pierde la pista («el profesor Carranza» → «Carranza»), así que se toma de ese texto ya filtrado.
 */
export function anonimizarSesion(estado: object): unknown {
  const guardado = anonimizarDatos(estado, SIN_TERCEROS) as Record<string, unknown>;
  // «revision_aparte» es la revisión del texto que dejó para seguir con otro.
  for (const clave of ["revision", "revision_aparte"]) {
    if (clave in guardado) guardado[clave] = anonimizarRevision((estado as Record<string, unknown>)[clave], guardado[clave]);
  }
  return guardado;
}

function anonimizarRevision(sinFiltrar: unknown, guardada: unknown): unknown {
  if (!sinFiltrar || typeof sinFiltrar !== "object" || Array.isArray(sinFiltrar)) return guardada;
  const revision = sinFiltrar as { texto?: unknown; huella?: unknown; errores?: unknown };
  // La huella no es un dato del alumno: la regex de celular podría partirla.
  const filtrada = { ...(guardada as object), ...("huella" in revision && { huella: revision.huella }) };
  if (typeof revision.texto !== "string") return filtrada;
  const original = revision.texto;
  const texto = anonimizar(original);
  // Dónde quedó cada marca en el texto original.
  const tramos: Array<Tramo & { marca: string }> = [];
  let fin = 0;
  const partes = texto.split(MARCA);
  for (let i = 1; i < partes.length; i += 2) {
    const desde = fin + partes[i - 1].length;
    const hasta = partes[i + 1] ? original.indexOf(partes[i + 1], desde) : i + 2 < partes.length ? desde : original.length;
    if (hasta < 0) break;
    tramos.push({ desde, hasta, marca: partes[i] });
    fin = hasta;
  }
  const errores = Array.isArray(revision.errores) ? revision.errores : null;
  // «regla» y «caso» son frases del revisor: ahí el nombre puede ir entero, por partes o ya con su tilde.
  const nombres = tramos.filter(({ marca }) => marca === "[nombre]").map(({ desde, hasta }) => original.slice(desde, hasta).trim());
  const partesDeNombre = nombres.flatMap((nombre) => [nombre, ...(nombre.match(/\p{Lu}[\p{L}'’-]+/gu) ?? [])]).filter(Boolean);
  const sinNombres = (frase: string) => partesDeNombre.reduce((salida, nombre) => {
    const plano = new RegExp(`(?<![\\p{L}\\p{N}])${escapar(sinTilde(nombre))}(?![\\p{L}\\p{N}])`, "gu");
    const hallados = [...sinTilde(salida).matchAll(plano)].map((m) => ({ desde: m.index, hasta: m.index + m[0].length }));
    return reemplazarTramos(salida, hallados.filter(({ desde }) => /\p{Lu}/u.test(salida[desde]) || !/\p{Lu}/u.test(nombre)), "[nombre]");
  }, frase.normalize("NFC"));
  return {
    ...filtrada,
    texto,
    ...(errores && {
      errores: errores.map((error, n) => {
        const filtrado = { ...(guardada as { errores: object[] }).errores[n] } as Record<string, unknown>;
        for (const campo of ["regla", "caso"]) {
          if (typeof filtrado[campo] === "string") filtrado[campo] = sinNombres(filtrado[campo]);
        }
        const { fragmento, correccion, estado: avance } = (error ?? {}) as Record<string, unknown>;
        if (typeof fragmento !== "string" || typeof correccion !== "string") return filtrado;
        if (texto.includes(fragmento)) return { ...filtrado, fragmento, correccion: corregidoSinNombre(fragmento, correccion, avance) };
        const inicio = original.indexOf(fragmento);
        if (inicio < 0) return filtrado;
        let nuevo = fragmento;
        let corregido = correccion;
        for (const { desde, hasta, marca } of [...tramos].reverse()) {
          const a = Math.max(desde - inicio, 0);
          const b = Math.min(hasta - inicio, fragmento.length);
          if (a >= b) continue;
          nuevo = nuevo.slice(0, a) + marca + nuevo.slice(b);
          corregido = corregido.replace(fragmento.slice(a, b), marca);
        }
        return { ...filtrado, fragmento: nuevo, correccion: corregidoSinNombre(nuevo, anonimizar(corregido, SIN_TERCEROS), avance) };
      }),
    }),
  };
}

// Los UUID de cada gesto no son datos del alumno. La regex de celular parte un tramo como 9123-45678.
// La pista del banco va dentro del mensaje del tutor. Si «María» pasa a [nombre], al reabrir la caja no coincide.
export function anonimizarEstado(estado: unknown): unknown {
  const anonimo = anonimizarDatos(estado, SIN_TERCEROS);
  if (!estado || typeof estado !== "object" || Array.isArray(estado)) return anonimo;
  if (!anonimo || typeof anonimo !== "object" || Array.isArray(anonimo)) return anonimo;
  const original = estado as Record<string, unknown>;
  const guardado = { ...(anonimo as Record<string, unknown>) };
  if ("operaciones" in original) guardado.operaciones = original.operaciones;
  if ("mensajes_ultimo" in original) guardado.mensajes_ultimo = original.mensajes_ultimo;
  if ("cita_ultima" in original) guardado.cita_ultima = original.cita_ultima;
  if ("ideas" in original) guardado.ideas = anonimizarIdeas(original.ideas);
  return guardado;
}

function anonimizarIdeas(valor: unknown): unknown {
  if (!Array.isArray(valor)) return anonimizarDatos(valor, SIN_TERCEROS);
  return valor.map((idea) => {
    if (!idea || typeof idea !== "object" || Array.isArray(idea)) return anonimizarDatos(idea, SIN_TERCEROS);
    const fila = { ...(idea as Record<string, unknown>) };
    if (typeof fila.texto === "string") fila.texto = anonimizar(fila.texto, SIN_TERCEROS);
    return fila;
  });
}
