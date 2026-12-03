// Indicadores de la sala docente. Función pura: recibe filas de la base y devuelve
// lo que la vista muestra. El diseño sigue la literatura de learning analytics:
// pocos indicadores, ligados al temario y con una acción sugerida para cada uno.

import { normalizar, paginasDeTema, SIN_TEMA, temaDePaginas, temaDeTexto, type Tema } from "./temas";

export type FilaTurno = {
  sesion_id: string;
  alumno: string;
  de_demo: boolean;
  rol: string;
  texto: string | null;
  paginas: unknown;
  creado: string;
};

export type FilaPrueba = {
  sesion_id: string;
  alumno: string;
  de_demo: boolean;
  estado: unknown;
  actualizado: string;
};

export type Consulta = {
  sesionId: string;
  alumno: string;
  texto: string;
  creado: string;
  tema: Tema;
  sinSoporte: boolean;
};

export type GrupoPregunta = {
  texto: string;
  tema: Tema;
  veces: number;
  alumnos: number;
  sesionId: string;
};

export type Fallo = {
  sesionId: string;
  alumno: string;
  enunciado: string;
  elegida: string;
  correcta: string;
  porQue: string;
};

export type FilaTema = {
  tema: Tema;
  preguntas: number;
  alumnos: number;
  respuestas: number;
  aciertos: number;
  tasa: number | null;
  fallos: Fallo[];
  pedidos: string[];
};

export type FilaAlumno = {
  alumno: string;
  sesionReciente: string;
  preguntas: number;
  respuestas: number;
  aciertos: number;
  tasa: number | null;
  temasDificiles: Tema[];
  ultimo: string;
};

export type Accion = { texto: string; ancla: string };

export type Panel = {
  resumen: {
    alumnos: number;
    alumnosSemana: number;
    conversaciones: number;
    preguntas: number;
    preguntasSemana: number;
    respuestas: number;
    aciertos: number;
    tasa: number | null;
    sinSoporte: number;
  };
  temas: FilaTema[];
  frecuentes: GrupoPregunta[];
  vacios: Consulta[];
  semanas: { inicio: string; preguntas: number; alumnos: number }[];
  franjas: { nombre: string; preguntas: number }[];
  alumnos: FilaAlumno[];
  acciones: Accion[];
};

const DIA = 24 * 60 * 60 * 1000;
// Perú no tiene horario de verano: Lima es UTC-5 todo el año.
const LIMA = -5 * 60 * 60 * 1000;
const MIN_RESPUESTAS = 3;

const RESPUESTA_QUIZ = /^(?:la\s+|el\s+|opcion\s+)?(?:a|b|c|1|2|3|primera|primero|segunda|segundo|tercera|tercero)[.)!]?$/;
const RELLENO = /^(?:hola|holi|buenas|buenos dias|buenas tardes|buenas noches|gracias|muchas gracias|ok|okay|vale|si|no|listo|chau|adios|perfecto|entiendo|ya)[\s.!¡?¿]*$/;

const VACIAS = new Set(
  ("que como cual cuales cuando donde quien por para con sin una uno unos unas los las del el la lo le les se "
    + "me te mi tu su sus es son esta este esto estos estas eso esa ese hay ser fue muy mas pero porque "
    + "puedes podrias explicame explica dime ayuda ayudame quiero saber necesito hola gracias favor "
    + "tengo duda sobre tema y o a de en al un no si ya").split(" "),
);

export function esConsulta(texto: string | null): texto is string {
  if (!texto) return false;
  const limpio = normalizar(texto);
  if (limpio.length < 4) return false;
  if (RESPUESTA_QUIZ.test(limpio) || RELLENO.test(limpio)) return false;
  return true;
}

export function palabras(texto: string): Set<string> {
  const salida = new Set<string>();
  for (const cruda of normalizar(texto).split(/[^a-zñ0-9]+/)) {
    if (cruda.length < 3 || VACIAS.has(cruda)) continue;
    // Raíz mínima: «tildes» y «tilde» cuentan igual.
    salida.add(cruda.length > 4 ? cruda.replace(/(es|s)$/, "") : cruda);
  }
  return salida;
}

export function parecido(a: Set<string>, b: Set<string>): number {
  if (a.size === 0 || b.size === 0) return 0;
  let comunes = 0;
  for (const palabra of a) if (b.has(palabra)) comunes += 1;
  return comunes / (a.size + b.size - comunes);
}

function paginasDe(valor: unknown): number[] {
  if (!Array.isArray(valor)) return [];
  const salida: number[] = [];
  for (const item of valor) {
    const pagina = Number((item as { page?: unknown })?.page);
    if (Number.isFinite(pagina)) salida.push(pagina);
  }
  return salida;
}

// Pluma guarda las páginas recuperadas para todo el hilo, no las que usó en
// esta respuesta. La línea «Fuente:» del cierre sí lista solo las citadas:
// «Fuente: material del curso (p. 12, p. 14).» o «Fuente: ninguna.».
// Devuelve null si la respuesta no trae esa línea (p. ej., una práctica).
export function paginasCitadas(texto: string | null): number[] | null {
  if (!texto) return null;
  const lineas = texto.match(/^\s*Fuente:.*$/gim);
  if (!lineas) return null;
  return [...lineas[lineas.length - 1].matchAll(/p\.\s*(\d+)/g)].map((m) => Number(m[1]));
}

function diceSinSoporte(texto: string | null): boolean {
  return Boolean(texto && normalizar(texto).includes("no tengo soporte"));
}

export function consultas(turnos: FilaTurno[]): Consulta[] {
  const ordenados = [...turnos].sort((a, b) =>
    a.sesion_id === b.sesion_id ? a.creado.localeCompare(b.creado) : a.sesion_id.localeCompare(b.sesion_id),
  );
  const salida: Consulta[] = [];
  ordenados.forEach((turno, i) => {
    if (turno.rol !== "user" || !esConsulta(turno.texto)) return;
    const siguiente = ordenados[i + 1];
    const respuesta = siguiente && siguiente.sesion_id === turno.sesion_id && siguiente.rol === "assistant" ? siguiente : null;
    const citadas = paginasCitadas(respuesta?.texto ?? null);
    const paginas = citadas ?? paginasDe(respuesta?.paginas);
    const tema = temaDePaginas(paginas) ?? temaDeTexto(turno.texto) ?? SIN_TEMA;
    salida.push({
      sesionId: turno.sesion_id,
      alumno: turno.alumno,
      texto: turno.texto,
      creado: turno.creado,
      tema,
      sinSoporte: diceSinSoporte(respuesta?.texto ?? null),
    });
  });
  return salida;
}

// Agrupa preguntas parecidas dentro de un mismo tema. Es un primer paso sin IA:
// el agrupamiento por significado (embeddings) queda para después.
export function agrupar(lista: Consulta[], umbral = 0.5): GrupoPregunta[] {
  const grupos: { base: Set<string>; tema: Tema; textos: Consulta[]; alumnos: Set<string> }[] = [];
  for (const consulta of lista) {
    const clave = palabras(consulta.texto);
    if (clave.size === 0) continue;
    const grupo = grupos.find((g) => g.tema.id === consulta.tema.id && parecido(g.base, clave) >= umbral);
    if (grupo) {
      grupo.textos.push(consulta);
      grupo.alumnos.add(consulta.alumno);
    } else {
      grupos.push({ base: clave, tema: consulta.tema, textos: [consulta], alumnos: new Set([consulta.alumno]) });
    }
  }
  return grupos
    .map((g) => {
      const representante = [...g.textos].sort((a, b) => a.texto.length - b.texto.length)[0];
      return {
        texto: recortar(representante.texto, 220),
        tema: g.tema,
        veces: g.textos.length,
        alumnos: g.alumnos.size,
        sesionId: representante.sesionId,
      };
    })
    .sort((a, b) => b.alumnos - a.alumnos || b.veces - a.veces);
}

function recortar(texto: string, largo: number): string {
  const limpio = texto.replace(/\s+/g, " ").trim();
  return limpio.length > largo ? `${limpio.slice(0, largo - 1)}…` : limpio;
}

type Item = { enunciado?: unknown; opciones?: unknown; correcta?: unknown; elegida?: unknown; por_que?: unknown };
type Practica = {
  sesionId: string;
  alumno: string;
  pedido: string;
  tema: Tema;
  respuestas: number;
  aciertos: number;
  fallos: Fallo[];
};

function opcion(opciones: unknown, letra: string): string {
  const texto = opciones && typeof opciones === "object" ? (opciones as Record<string, unknown>)[letra] : undefined;
  return typeof texto === "string" && texto ? `${letra}) ${texto}` : letra;
}

export function practicas(filas: FilaPrueba[]): Practica[] {
  const salida: Practica[] = [];
  for (const fila of filas) {
    const estado = fila.estado as { anteriores?: unknown } | null;
    if (!estado || typeof estado !== "object") continue;
    const todas = [...(Array.isArray(estado.anteriores) ? estado.anteriores : []), estado];
    for (const prueba of todas) {
      if (!prueba || typeof prueba !== "object") continue;
      const p = prueba as { tema?: unknown; preguntas?: unknown; indice?: unknown; aciertos?: unknown };
      const items = Array.isArray(p.preguntas) ? (p.preguntas as Item[]) : [];
      if (items.length === 0) continue;
      const pedido = typeof p.tema === "string" ? p.tema : "";
      const practica: Practica = {
        sesionId: fila.sesion_id,
        alumno: fila.alumno,
        pedido,
        tema: temaDeTexto(pedido) ?? SIN_TEMA,
        respuestas: 0,
        aciertos: 0,
        fallos: [],
      };
      const conDetalle = items.some((item) => typeof item.elegida === "string");
      if (conDetalle) {
        for (const item of items) {
          if (typeof item.elegida !== "string") continue;
          practica.respuestas += 1;
          if (item.elegida === item.correcta) {
            practica.aciertos += 1;
          } else {
            practica.fallos.push({
              sesionId: fila.sesion_id,
              alumno: fila.alumno,
              enunciado: String(item.enunciado ?? ""),
              elegida: opcion(item.opciones, item.elegida),
              correcta: opcion(item.opciones, String(item.correcta ?? "")),
              porQue: String(item.por_que ?? ""),
            });
          }
        }
      } else {
        // Pruebas guardadas antes de registrar la opción: solo hay el conteo.
        const indice = Number(p.indice);
        practica.respuestas = Number.isFinite(indice) ? Math.min(Math.max(indice, 0), items.length) : 0;
        const aciertos = Number(p.aciertos);
        practica.aciertos = Number.isFinite(aciertos) ? Math.min(Math.max(aciertos, 0), practica.respuestas) : 0;
      }
      if (practica.respuestas > 0) salida.push(practica);
    }
  }
  return salida;
}

function inicioSemana(fecha: string): string {
  const lima = new Date(new Date(fecha).getTime() + LIMA);
  const dia = (lima.getUTCDay() + 6) % 7;
  const lunes = new Date(Date.UTC(lima.getUTCFullYear(), lima.getUTCMonth(), lima.getUTCDate() - dia));
  return lunes.toISOString().slice(0, 10);
}

function franja(fecha: string): number {
  const hora = new Date(new Date(fecha).getTime() + LIMA).getUTCHours();
  if (hora < 6) return 3;
  if (hora < 12) return 0;
  if (hora < 18) return 1;
  return 2;
}

function tasa(aciertos: number, respuestas: number): number | null {
  return respuestas > 0 ? aciertos / respuestas : null;
}

function pct(valor: number): string {
  return `${Math.round(valor * 100)} %`;
}

export function armarPanel(
  turnosEntrada: FilaTurno[],
  pruebasEntrada: FilaPrueba[],
  opciones: { incluirDemo?: boolean; ahora?: Date } = {},
): Panel {
  const ahora = (opciones.ahora ?? new Date()).getTime();
  const turnos = opciones.incluirDemo ? turnosEntrada : turnosEntrada.filter((t) => !t.de_demo);
  const pruebasFilas = opciones.incluirDemo ? pruebasEntrada : pruebasEntrada.filter((p) => !p.de_demo);

  const lista = consultas(turnos);
  const hechas = practicas(pruebasFilas);
  const semanaAtras = ahora - 7 * DIA;

  // Por tema
  const porTema = new Map<string, FilaTema & { alumnosSet: Set<string> }>();
  const fila = (tema: Tema) => {
    let actual = porTema.get(tema.id);
    if (!actual) {
      actual = { tema, preguntas: 0, alumnos: 0, respuestas: 0, aciertos: 0, tasa: null, fallos: [], pedidos: [], alumnosSet: new Set() };
      porTema.set(tema.id, actual);
    }
    return actual;
  };
  for (const consulta of lista) {
    const actual = fila(consulta.tema);
    actual.preguntas += 1;
    actual.alumnosSet.add(consulta.alumno);
  }
  for (const practica of hechas) {
    const actual = fila(practica.tema);
    actual.respuestas += practica.respuestas;
    actual.aciertos += practica.aciertos;
    actual.fallos.push(...practica.fallos);
    actual.alumnosSet.add(practica.alumno);
    if (practica.tema.id === SIN_TEMA.id && practica.pedido && !actual.pedidos.includes(practica.pedido)) {
      actual.pedidos.push(practica.pedido);
    }
  }
  const temas = [...porTema.values()]
    .map(({ alumnosSet, ...resto }) => ({ ...resto, alumnos: alumnosSet.size, tasa: tasa(resto.aciertos, resto.respuestas) }))
    .sort((a, b) => b.preguntas + b.respuestas - (a.preguntas + a.respuestas));

  // Por alumno
  const porAlumno = new Map<string, FilaAlumno & { temasMal: Map<string, { tema: Tema; r: number; a: number }> }>();
  const alumnoDe = (nombre: string, sesion: string, fecha: string) => {
    let actual = porAlumno.get(nombre);
    if (!actual) {
      actual = { alumno: nombre, sesionReciente: sesion, preguntas: 0, respuestas: 0, aciertos: 0, tasa: null, temasDificiles: [], ultimo: fecha, temasMal: new Map() };
      porAlumno.set(nombre, actual);
    }
    if (fecha > actual.ultimo) {
      actual.ultimo = fecha;
      actual.sesionReciente = sesion;
    }
    return actual;
  };
  for (const consulta of lista) alumnoDe(consulta.alumno, consulta.sesionId, consulta.creado).preguntas += 1;
  for (const filaPrueba of pruebasFilas) alumnoDe(filaPrueba.alumno, filaPrueba.sesion_id, filaPrueba.actualizado);
  for (const practica of hechas) {
    const actual = porAlumno.get(practica.alumno)!;
    actual.respuestas += practica.respuestas;
    actual.aciertos += practica.aciertos;
    const previo = actual.temasMal.get(practica.tema.id) ?? { tema: practica.tema, r: 0, a: 0 };
    previo.r += practica.respuestas;
    previo.a += practica.aciertos;
    actual.temasMal.set(practica.tema.id, previo);
  }
  const alumnos = [...porAlumno.values()]
    .map(({ temasMal, ...resto }) => ({
      ...resto,
      tasa: tasa(resto.aciertos, resto.respuestas),
      temasDificiles: [...temasMal.values()].filter((t) => t.r > 0 && t.a / t.r < 0.5).map((t) => t.tema),
    }))
    .sort((a, b) => (a.tasa ?? 2) - (b.tasa ?? 2) || b.preguntas - a.preguntas);

  // Tiempo
  const semanasMapa = new Map<string, { preguntas: number; alumnos: Set<string> }>();
  const franjas = [
    { nombre: "Mañana (6–12 h)", preguntas: 0 },
    { nombre: "Tarde (12–18 h)", preguntas: 0 },
    { nombre: "Noche (18–24 h)", preguntas: 0 },
    { nombre: "Madrugada (0–6 h)", preguntas: 0 },
  ];
  for (const consulta of lista) {
    const clave = inicioSemana(consulta.creado);
    const actual = semanasMapa.get(clave) ?? { preguntas: 0, alumnos: new Set<string>() };
    actual.preguntas += 1;
    actual.alumnos.add(consulta.alumno);
    semanasMapa.set(clave, actual);
    franjas[franja(consulta.creado)].preguntas += 1;
  }
  const semanas: Panel["semanas"] = [];
  const estaSemana = inicioSemana(new Date(ahora).toISOString());
  for (let i = 7; i >= 0; i -= 1) {
    const inicio = new Date(new Date(`${estaSemana}T00:00:00Z`).getTime() - i * 7 * DIA).toISOString().slice(0, 10);
    const actual = semanasMapa.get(inicio);
    semanas.push({ inicio, preguntas: actual?.preguntas ?? 0, alumnos: actual?.alumnos.size ?? 0 });
  }

  const respuestas = hechas.reduce((s, p) => s + p.respuestas, 0);
  const aciertos = hechas.reduce((s, p) => s + p.aciertos, 0);
  const vacios = lista.filter((c) => c.sinSoporte).sort((a, b) => b.creado.localeCompare(a.creado));
  const recientes = lista.filter((c) => new Date(c.creado).getTime() >= semanaAtras);

  const resumen: Panel["resumen"] = {
    alumnos: porAlumno.size,
    alumnosSemana: new Set(recientes.map((c) => c.alumno)).size,
    conversaciones: new Set(lista.map((c) => c.sesionId)).size,
    preguntas: lista.length,
    preguntasSemana: recientes.length,
    respuestas,
    aciertos,
    tasa: tasa(aciertos, respuestas),
    sinSoporte: vacios.length,
  };

  const frecuentes = agrupar(lista.filter((c) => !c.sinSoporte));

  return {
    resumen,
    temas,
    frecuentes,
    vacios,
    semanas,
    franjas,
    alumnos,
    acciones: acciones(resumen, temas, alumnos),
  };
}

function acciones(resumen: Panel["resumen"], temas: FilaTema[], alumnos: FilaAlumno[]): Accion[] {
  const salida: Accion[] = [];
  const delManual = temas.filter((t) => t.tema.id !== SIN_TEMA.id);

  const dificil = delManual
    .filter((t) => t.tasa !== null && t.respuestas >= MIN_RESPUESTAS && t.tasa < 0.7)
    .sort((a, b) => (a.tasa ?? 1) - (b.tasa ?? 1))[0];
  if (dificil && dificil.tasa !== null) {
    salida.push({
      texto: `Repasar ${dificil.tema.nombre} (${paginasDeTema(dificil.tema)}): en las prácticas se acierta el ${pct(dificil.tasa)} (${dificil.aciertos} de ${dificil.respuestas}).`,
      ancla: "errores",
    });
  }

  const consultado = [...delManual].sort((a, b) => b.preguntas - a.preguntas)[0];
  if (consultado && consultado.preguntas >= 3 && resumen.preguntas > 0) {
    salida.push({
      texto: `${consultado.tema.nombre} reúne el ${pct(consultado.preguntas / resumen.preguntas)} de las preguntas (${consultado.alumnos} ${consultado.alumnos === 1 ? "alumno" : "alumnos"}). Puede valer un ejemplo más en clase.`,
      ancla: "temas",
    });
  }

  if (resumen.sinSoporte > 0) {
    salida.push({
      texto: `${resumen.sinSoporte} ${resumen.sinSoporte === 1 ? "pregunta no encontró" : "preguntas no encontraron"} respaldo en el manual. Revisa si piden material nuevo o están fuera del curso.`,
      ancla: "vacios",
    });
  }

  const enRiesgo = alumnos.filter((a) => a.tasa !== null && a.respuestas >= MIN_RESPUESTAS && a.tasa < 0.5);
  if (enRiesgo.length > 0) {
    salida.push({
      texto: `${enRiesgo.length} ${enRiesgo.length === 1 ? "alumno acierta" : "alumnos aciertan"} menos de la mitad en sus prácticas. Conviene acompañarlos.`,
      ancla: "alumnos",
    });
  }
  return salida;
}
