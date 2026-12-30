// Indicadores de la sala docente. Función pura: recibe filas de la base y devuelve
// lo que la vista muestra. El diseño sigue la literatura de learning analytics:
// pocos indicadores, ligados al temario y con una acción sugerida para cada uno.

import { normalizar, paginasDeTema, SIN_TEMA, temaDeError, temaDePaginas, temaDeTexto, type Tema } from "./temas";

export type FilaTurno = {
  sesion_id: string;
  alumno: string;
  de_demo: boolean;
  rol: string;
  texto: string | null;
  paginas: unknown;
  creado: string;
  // Desde la migración 20261203130000. Opcionales: los datos viejos no los traen.
  turno_id?: string;
  politica?: string | null;
  valoracion?: number | null;
  tipo_error?: string | null;
  detalle?: string | null;
  resuelto?: boolean | null;
  vector?: unknown;
  validado?: boolean | null;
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
  turnoId?: string;
  // Política con la que respondió EDÜKA (pista, explicar, explicar_solucion…).
  politica?: string;
  valoracion?: 1 | -1;
  tipoError?: string;
  detalle?: string;
  resuelto?: boolean;
  validado?: boolean | null;
  vector?: number[];
  // EDÜKA explicó la solución sin haber dado antes una pista en esa conversación.
  sinIntentar?: boolean;
};

export type GrupoPregunta = {
  texto: string;
  tema: Tema;
  // Todos los temas del grupo, el representativo primero. Si hay más de uno, el grupo cruza temas.
  temas: Tema[];
  veces: number;
  alumnos: number;
  sesionId: string;
  alumno: string;
};

export type EjemploTema = {
  tema: Tema;
  ejemplos: GrupoPregunta[];
};

export type FiltroCasos = {
  temaId?: string;
  tipoError?: string;
  senal?: "solucion" | "pulgar" | "respaldo";
};

export type PuntoTema = { id: string; nombre: string; n: number };

export type TendenciaTema = {
  id: string;
  nombre: string;
  antes: number;
  ahora: number;
  delta: number;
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

export type GrupoError = {
  tipo: string;
  casos: Consulta[];
  alumnos: number;
  confirmados: number;
};

export type Ayuda = {
  respuestas: number;
  porPolitica: { politica: string; nombre: string; n: number }[];
  pistas: number;
  soluciones: number;
  resueltoSolo: number;
  resueltoPluma: number;
  alumnosSolucion: { alumno: string; soluciones: number; pistas: number; sesionId: string }[];
};

export type Valoraciones = {
  utiles: number;
  noUtiles: number;
  porTema: { tema: Tema; utiles: number; noUtiles: number }[];
  malas: Consulta[];
};

export type ErroresIA = {
  grupos: GrupoError[];
  pendientes: Consulta[];
  revisados: number;
  confirmados: number;
  etiquetados: number;
  // Descartes que siguen en el historial para poder deshacerlos.
  descartes: Consulta[];
};

export type SerieHistorica = {
  practicas: number;
  respuestas: number;
  aciertos: number;
  alumnos: number;
};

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
    ventanaDias: number | null;
    notaActivos: string;
  };
  historico: SerieHistorica;
  incompatibles: number;
  tendenciaPeriodo: string;
  temas: FilaTema[];
  frecuentes: GrupoPregunta[];
  vacios: Consulta[];
  semanas: { inicio: string; preguntas: number; alumnos: number; porTema: PuntoTema[] }[];
  tendencia: TendenciaTema[];
  franjas: { nombre: string; preguntas: number }[];
  alumnos: FilaAlumno[];
  ayuda: Ayuda;
  valoraciones: Valoraciones;
  erroresIA: ErroresIA;
  acciones: Accion[];
};

export const NOMBRE_POLITICA: Record<string, string> = {
  explicar: "Explicación",
  pista: "Pista",
  explicar_solucion: "Solución explicada",
  felicitar: "Respuesta correcta",
  quiz: "Práctica",
  no_tengo_soporte: "Sin respaldo",
  pedir_precision: "Pidió precisar",
  citar_rae: "Consulta a la RAE",
  revisar_material: "Revisar el material",
  conversar: "Conversación",   // motor nuevo (tutor/): saludo, charla o consulta sin herramientas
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

// En las filas antiguas, la línea «Fuente:» del cierre lista las páginas citadas:
// «Fuente: material del curso (p. 12, p. 14).» o «Fuente: ninguna.».
// Devuelve null si la respuesta no trae esa línea (p. ej., una práctica).
export function paginasCitadas(texto: string | null): number[] | null {
  if (!texto) return null;
  const lineas = texto.match(/^[ \t]*Fuente:.*$/gim);
  if (!lineas) return null;
  return [...lineas[lineas.length - 1].matchAll(/p\.\s*(\d+)/g)].map((m) => Number(m[1]));
}

function vectorDe(valor: unknown): number[] | undefined {
  if (!Array.isArray(valor) || valor.length === 0) return undefined;
  return valor.every((x) => typeof x === "number") ? (valor as number[]) : undefined;
}

export function coseno(a: number[], b: number[]): number {
  if (a.length !== b.length || a.length === 0) return 0;
  let punto = 0;
  let na = 0;
  let nb = 0;
  for (let i = 0; i < a.length; i += 1) {
    punto += a[i] * b[i];
    na += a[i] * a[i];
    nb += b[i] * b[i];
  }
  return na && nb ? punto / Math.sqrt(na * nb) : 0;
}

function diceSinSoporte(texto: string | null): boolean {
  return /no tengo soporte|ese tema no esta en el material del curso/.test(normalizar(texto ?? ""));
}

function datosDeRespuesta(valor: unknown): { pregunta_id?: unknown; citados?: unknown; recuperados?: unknown } {
  return valor && typeof valor === "object" && !Array.isArray(valor) ? valor : {};
}

export function consultas(turnos: FilaTurno[]): Consulta[] {
  const ordenados = [...turnos].sort((a, b) =>
    a.sesion_id === b.sesion_id ? a.creado.localeCompare(b.creado) : a.sesion_id.localeCompare(b.sesion_id),
  );
  const salida: Consulta[] = [];
  const conPista = new Set<string>();
  const respuestas = new Map<string, FilaTurno>();
  for (const turno of ordenados) {
    const pregunta = datosDeRespuesta(turno.paginas).pregunta_id;
    if (turno.rol === "assistant" && typeof pregunta === "string") {
      respuestas.set(`${turno.sesion_id}/${pregunta}`, turno);
    }
  }
  ordenados.forEach((turno, i) => {
    if (turno.rol !== "user" || !esConsulta(turno.texto)) return;
    const siguiente = ordenados[i + 1];
    const vinculada = respuestas.get(`${turno.sesion_id}/${turno.turno_id}`);
    const adyacente = siguiente?.sesion_id === turno.sesion_id && siguiente.rol === "assistant"
      && !datosDeRespuesta(siguiente.paginas).pregunta_id ? siguiente : null;
    const respuesta = vinculada ?? adyacente;
    const traza = datosDeRespuesta(respuesta?.paginas);
    const citadas = Array.isArray(traza.citados) ? paginasDe(traza.citados) : paginasCitadas(respuesta?.texto ?? null);
    const paginas = citadas ?? paginasDe(traza.recuperados ?? respuesta?.paginas);
    // Si la respuesta no citó páginas («Fuente: ninguna.»), se prueba con las palabras
    // del alumno y, al final, con el tipo de error que etiquetó la IA.
    const tema = temaDePaginas(paginas) ?? temaDeTexto(turno.texto) ?? temaDeError(turno.tipo_error) ?? SIN_TEMA;
    const vector = vectorDe(turno.vector);
    const sinIntentar = respuesta?.politica === "explicar_solucion" && !conPista.has(turno.sesion_id);
    if (respuesta?.politica === "pista") conPista.add(turno.sesion_id);
    salida.push({
      sesionId: turno.sesion_id,
      alumno: turno.alumno,
      texto: turno.texto,
      creado: turno.creado,
      tema,
      sinSoporte: diceSinSoporte(respuesta?.texto ?? null) || respuesta?.politica === "no_tengo_soporte",
      ...(turno.turno_id ? { turnoId: turno.turno_id } : {}),
      ...(sinIntentar ? { sinIntentar: true } : {}),
      ...(respuesta?.politica ? { politica: respuesta.politica } : {}),
      ...(turno.valoracion === 1 || turno.valoracion === -1 ? { valoracion: turno.valoracion } : {}),
      ...(turno.tipo_error ? { tipoError: turno.tipo_error, detalle: turno.detalle ?? "" } : {}),
      ...(typeof turno.resuelto === "boolean" ? { resuelto: turno.resuelto } : {}),
      ...(turno.validado !== undefined ? { validado: turno.validado } : {}),
      ...(vector ? { vector } : {}),
    });
  });
  return salida;
}

// Agrupa preguntas parecidas. Si la pregunta ya tiene vector (lo calcula etiquetar.py),
// compara por significado (coseno); si no, por palabras en común dentro del mismo tema.
// El umbral del coseno es una primera estimación: conviene ajustarlo con datos reales.
export const UMBRAL_COSENO = 0.86;

function temasDelGrupo(textos: Consulta[]): Tema[] {
  const conteo = new Map<string, { tema: Tema; n: number }>();
  for (const consulta of textos) {
    const fila = conteo.get(consulta.tema.id) ?? { tema: consulta.tema, n: 0 };
    fila.n += 1;
    conteo.set(consulta.tema.id, fila);
  }
  return [...conteo.values()]
    .sort((a, b) => b.n - a.n || a.tema.id.localeCompare(b.tema.id, "es"))
    .map((fila) => fila.tema);
}

export function agrupar(lista: Consulta[], umbral = 0.5, umbralCoseno = UMBRAL_COSENO): GrupoPregunta[] {
  const grupos: { base: Set<string>; vector?: number[]; textos: Consulta[]; alumnos: Set<string> }[] = [];
  for (const consulta of lista) {
    const clave = palabras(consulta.texto);
    if (clave.size === 0 && !consulta.vector) continue;
    const grupo = grupos.find((g) =>
      consulta.vector && g.vector
        ? coseno(g.vector, consulta.vector) >= umbralCoseno
        : g.textos[0].tema.id === consulta.tema.id && parecido(g.base, clave) >= umbral,
    );
    if (grupo) {
      grupo.textos.push(consulta);
      grupo.alumnos.add(consulta.alumno);
    } else {
      grupos.push({ base: clave, vector: consulta.vector, textos: [consulta], alumnos: new Set([consulta.alumno]) });
    }
  }
  return grupos
    .map((g) => {
      const representante = [...g.textos].sort((a, b) => a.texto.length - b.texto.length)[0];
      const temas = temasDelGrupo(g.textos);
      return {
        texto: recortar(representante.texto, 220),
        tema: temas[0],
        temas,
        veces: g.textos.length,
        alumnos: g.alumnos.size,
        sesionId: representante.sesionId,
        alumno: representante.alumno,
      };
    })
    .sort((a, b) => b.alumnos - a.alumnos || b.veces - a.veces);
}

/** Por tema, las preguntas típicas ya agrupadas. No devuelve cada hilo. */
export function ejemplosPorTema(lista: Consulta[], maximo = 3): EjemploTema[] {
  const porTema = new Map<string, EjemploTema>();
  for (const grupo of agrupar(lista)) {
    const fila = porTema.get(grupo.tema.id) ?? { tema: grupo.tema, ejemplos: [] };
    if (fila.ejemplos.length < maximo) fila.ejemplos.push(grupo);
    porTema.set(grupo.tema.id, fila);
  }
  return [...porTema.values()].sort(
    (a, b) =>
      b.ejemplos.reduce((s, e) => s + e.veces, 0) - a.ejemplos.reduce((s, e) => s + e.veces, 0),
  );
}

export function filtrarConsultas(lista: Consulta[], filtro: FiltroCasos): Consulta[] {
  return lista.filter((consulta) => {
    if (filtro.temaId && consulta.tema.id !== filtro.temaId) return false;
    if (filtro.tipoError && consulta.tipoError !== filtro.tipoError) return false;
    if (filtro.senal === "solucion" && !consulta.sinIntentar) return false;
    if (filtro.senal === "pulgar" && consulta.valoracion !== -1) return false;
    if (filtro.senal === "respaldo" && !consulta.sinSoporte) return false;
    return true;
  });
}

export function tiposDeError(lista: Consulta[]): string[] {
  return [...new Set(lista.map((c) => c.tipoError).filter((tipo): tipo is string => Boolean(tipo)))].sort((a, b) => a.localeCompare(b, "es"));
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
  // null: el intento no trae fecha propia (serie histórica). La prueba en curso usa actualizado.
  fecha: string | null;
};

function esRegistro(valor: unknown): valor is Record<string, unknown> {
  return !!valor && typeof valor === "object" && !Array.isArray(valor);
}

function fechaTexto(valor: unknown): string | null {
  if (typeof valor !== "string" || !valor) return null;
  return Number.isFinite(new Date(valor).getTime()) ? valor : null;
}

function opcion(opciones: unknown, letra: string): string {
  const texto = opciones && typeof opciones === "object" ? (opciones as Record<string, unknown>)[letra] : undefined;
  return typeof texto === "string" && texto ? `${letra}) ${texto}` : letra;
}

export function leerPruebas(filas: FilaPrueba[]): { practicas: Practica[]; incompatibles: number } {
  const salida: Practica[] = [];
  let incompatibles = 0;
  for (const fila of filas) {
    if (!esRegistro(fila.estado)) {
      incompatibles += 1;
      continue;
    }
    const estado = fila.estado;
    const anteriores = Array.isArray(estado.anteriores) ? estado.anteriores : [];
    const todas = [...anteriores, estado];
    let filaMala = estado.anteriores !== undefined && !Array.isArray(estado.anteriores);
    for (const prueba of todas) {
      if (!esRegistro(prueba)) {
        filaMala = true;
        continue;
      }
      if (prueba.preguntas !== undefined && !Array.isArray(prueba.preguntas)) {
        filaMala = true;
        continue;
      }
      const crudos = Array.isArray(prueba.preguntas) ? prueba.preguntas : [];
      const items: Item[] = [];
      for (const crudo of crudos) {
        if (!esRegistro(crudo)) {
          filaMala = true;
          continue;
        }
        items.push(crudo as Item);
      }
      if (items.length === 0) continue;
      const pedido = typeof prueba.tema === "string" ? prueba.tema : "";
      const propia = fechaTexto(prueba.fecha) ?? fechaTexto(prueba.actualizado);
      const practica: Practica = {
        sesionId: fila.sesion_id,
        alumno: fila.alumno,
        pedido,
        tema: temaDeTexto(pedido) ?? SIN_TEMA,
        respuestas: 0,
        aciertos: 0,
        fallos: [],
        fecha: propia ?? (prueba === estado ? fechaTexto(fila.actualizado) : null),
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
        const indice = Number(prueba.indice);
        practica.respuestas = Number.isFinite(indice) ? Math.min(Math.max(indice, 0), items.length) : 0;
        const aciertos = Number(prueba.aciertos);
        practica.aciertos = Number.isFinite(aciertos) ? Math.min(Math.max(aciertos, 0), practica.respuestas) : 0;
      }
      if (practica.respuestas > 0) salida.push(practica);
    }
    if (filaMala) incompatibles += 1;
  }
  return { practicas: salida, incompatibles };
}

export function practicas(filas: FilaPrueba[]): Practica[] {
  return leerPruebas(filas).practicas;
}

function inicioSemanaMs(ms: number): number {
  const lima = new Date(ms + LIMA);
  const dia = (lima.getUTCDay() + 6) % 7;
  const lunes = Date.UTC(lima.getUTCFullYear(), lima.getUTCMonth(), lima.getUTCDate() - dia);
  return lunes - LIMA;
}

function etiquetaTramo(ahora: number): string {
  const fmt = new Intl.DateTimeFormat("es-PE", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "America/Lima",
    hourCycle: "h23",
  });
  const fin = fmt.format(new Date(ahora));
  const finAntes = fmt.format(new Date(ahora - 7 * DIA));
  return `Mismo tramo hasta ${fin}, comparado con la semana anterior hasta ${finAntes}. No usa la semana anterior completa.`;
}

// Compara la semana en curso hasta ahora con el mismo día y hora de la semana anterior.
function tendenciaMismoTramo(lista: Consulta[], ahora: number): { filas: TendenciaTema[]; etiqueta: string } {
  const inicio = inicioSemanaMs(ahora);
  const inicioAntes = inicio - 7 * DIA;
  const finAntes = ahora - 7 * DIA;
  const contar = (desde: number, hasta: number) => {
    const mapa = new Map<string, { nombre: string; n: number }>();
    for (const consulta of lista) {
      const tiempo = new Date(consulta.creado).getTime();
      if (!Number.isFinite(tiempo) || tiempo < desde || tiempo > hasta) continue;
      const fila = mapa.get(consulta.tema.id) ?? { nombre: consulta.tema.nombre, n: 0 };
      fila.n += 1;
      mapa.set(consulta.tema.id, fila);
    }
    return mapa;
  };
  const antes = contar(inicioAntes, finAntes);
  const actual = contar(inicio, ahora);
  const ids = new Set([...antes.keys(), ...actual.keys()]);
  const filas = [...ids]
    .map((id) => {
      const antesN = antes.get(id)?.n ?? 0;
      const ahoraN = actual.get(id)?.n ?? 0;
      return {
        id,
        nombre: actual.get(id)?.nombre ?? antes.get(id)?.nombre ?? id,
        antes: antesN,
        ahora: ahoraN,
        delta: ahoraN - antesN,
      };
    })
    .filter((fila) => fila.delta !== 0)
    .sort((a, b) => b.delta - a.delta || a.nombre.localeCompare(b.nombre, "es"));
  return { filas, etiqueta: etiquetaTramo(ahora) };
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
  opciones: {
    incluirDemo?: boolean;
    ahora?: Date;
    ventanaDias?: number;
    activosExtra?: string[];
    incluyeQuiz?: boolean;
    avisoActivos?: string;
  } = {},
): Panel {
  const ahora = (opciones.ahora ?? new Date()).getTime();
  const ventana = opciones.ventanaDias;
  const desde = typeof ventana === "number" ? ahora - ventana * DIA : null;
  const enVentana = (fecha: string) => {
    const tiempo = new Date(fecha).getTime();
    return Number.isFinite(tiempo) && (desde === null || tiempo >= desde) && tiempo <= ahora + DIA;
  };
  const turnos = (opciones.incluirDemo ? turnosEntrada : turnosEntrada.filter((t) => !t.de_demo))
    .filter((t) => desde === null || enVentana(t.creado));
  const pruebasFilas = opciones.incluirDemo ? pruebasEntrada : pruebasEntrada.filter((p) => !p.de_demo);

  const lista = consultas(turnos);
  const leidas = leerPruebas(pruebasFilas);
  const hechas: Practica[] = [];
  const historicas: Practica[] = [];
  for (const practica of leidas.practicas) {
    if (desde === null) {
      hechas.push(practica);
      continue;
    }
    if (practica.fecha === null) historicas.push(practica);
    else if (enVentana(practica.fecha)) hechas.push(practica);
  }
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
  const alumnoDe = (nombre: string, sesion: string, fecha: string | null) => {
    let actual = porAlumno.get(nombre);
    if (!actual) {
      actual = { alumno: nombre, sesionReciente: sesion, preguntas: 0, respuestas: 0, aciertos: 0, tasa: null, temasDificiles: [], ultimo: fecha ?? "", temasMal: new Map() };
      porAlumno.set(nombre, actual);
    }
    if (fecha && fecha > actual.ultimo) {
      actual.ultimo = fecha;
      actual.sesionReciente = sesion;
    }
    return actual;
  };
  for (const consulta of lista) alumnoDe(consulta.alumno, consulta.sesionId, consulta.creado).preguntas += 1;
  for (const practica of hechas) {
    const actual = alumnoDe(practica.alumno, practica.sesionId, practica.fecha);
    actual.respuestas += practica.respuestas;
    actual.aciertos += practica.aciertos;
    const previo = actual.temasMal.get(practica.tema.id) ?? { tema: practica.tema, r: 0, a: 0 };
    previo.r += practica.respuestas;
    previo.a += practica.aciertos;
    actual.temasMal.set(practica.tema.id, previo);
  }
  // Quiz o práctica paso a paso: cuentan en el total aunque no tengan turnos ni opción múltiple.
  for (const nombre of opciones.activosExtra ?? []) {
    if (nombre && !porAlumno.has(nombre)) alumnoDe(nombre, "", null);
  }
  const alumnos = [...porAlumno.values()]
    .map(({ temasMal, ...resto }) => ({
      ...resto,
      tasa: tasa(resto.aciertos, resto.respuestas),
      temasDificiles: [...temasMal.values()].filter((t) => t.r > 0 && t.a / t.r < 0.5).map((t) => t.tema),
    }))
    .sort((a, b) => (a.tasa ?? 2) - (b.tasa ?? 2) || b.preguntas - a.preguntas);

  // Tiempo
  const semanasMapa = new Map<string, { preguntas: number; alumnos: Set<string>; porTema: Map<string, { nombre: string; n: number }> }>();
  const franjas = [
    { nombre: "Mañana (6–12 h)", preguntas: 0 },
    { nombre: "Tarde (12–18 h)", preguntas: 0 },
    { nombre: "Noche (18–24 h)", preguntas: 0 },
    { nombre: "Madrugada (0–6 h)", preguntas: 0 },
  ];
  for (const consulta of lista) {
    const clave = inicioSemana(consulta.creado);
    const actual = semanasMapa.get(clave) ?? { preguntas: 0, alumnos: new Set<string>(), porTema: new Map() };
    actual.preguntas += 1;
    actual.alumnos.add(consulta.alumno);
    const delTema = actual.porTema.get(consulta.tema.id) ?? { nombre: consulta.tema.nombre, n: 0 };
    delTema.n += 1;
    actual.porTema.set(consulta.tema.id, delTema);
    semanasMapa.set(clave, actual);
    franjas[franja(consulta.creado)].preguntas += 1;
  }
  const semanas: Panel["semanas"] = [];
  const estaSemana = inicioSemana(new Date(ahora).toISOString());
  for (let i = 7; i >= 0; i -= 1) {
    const inicio = new Date(new Date(`${estaSemana}T00:00:00Z`).getTime() - i * 7 * DIA).toISOString().slice(0, 10);
    const actual = semanasMapa.get(inicio);
    semanas.push({
      inicio,
      preguntas: actual?.preguntas ?? 0,
      alumnos: actual?.alumnos.size ?? 0,
      porTema: [...(actual?.porTema.entries() ?? [])]
        .map(([id, valor]) => ({ id, nombre: valor.nombre, n: valor.n }))
        .sort((a, b) => b.n - a.n),
    });
  }
  const { filas: tendencia, etiqueta: tendenciaPeriodo } = tendenciaMismoTramo(lista, ahora);

  const respuestas = hechas.reduce((s, p) => s + p.respuestas, 0);
  const aciertos = hechas.reduce((s, p) => s + p.aciertos, 0);
  const vacios = lista.filter((c) => c.sinSoporte).sort((a, b) => b.creado.localeCompare(a.creado));
  const recientes = lista.filter((c) => new Date(c.creado).getTime() >= semanaAtras);
  const activos = new Set(recientes.map((c) => c.alumno));
  for (const practica of hechas) {
    if (practica.fecha && new Date(practica.fecha).getTime() >= semanaAtras) activos.add(practica.alumno);
  }
  for (const nombre of opciones.activosExtra ?? []) if (nombre) activos.add(nombre);
  const notaBase = opciones.incluyeQuiz
    ? "con preguntas, prácticas o quiz en los últimos 7 días"
    : "con preguntas o prácticas en los últimos 7 días";

  const resumen: Panel["resumen"] = {
    alumnos: porAlumno.size,
    alumnosSemana: activos.size,
    conversaciones: new Set(lista.map((c) => c.sesionId)).size,
    preguntas: lista.length,
    preguntasSemana: recientes.length,
    respuestas,
    aciertos,
    tasa: tasa(aciertos, respuestas),
    sinSoporte: vacios.length,
    ventanaDias: ventana ?? null,
    notaActivos: opciones.avisoActivos ? `${notaBase}. ${opciones.avisoActivos}` : notaBase,
  };
  const historico: SerieHistorica = {
    practicas: historicas.length,
    respuestas: historicas.reduce((s, p) => s + p.respuestas, 0),
    aciertos: historicas.reduce((s, p) => s + p.aciertos, 0),
    alumnos: new Set(historicas.map((p) => p.alumno)).size,
  };

  const frecuentes = agrupar(lista.filter((c) => !c.sinSoporte));
  const ayuda = calcularAyuda(lista);
  const valoraciones = calcularValoraciones(lista);
  const erroresIA = calcularErroresIA(lista);

  return {
    resumen,
    historico,
    incompatibles: leidas.incompatibles,
    temas,
    frecuentes,
    vacios,
    semanas,
    tendencia,
    tendenciaPeriodo,
    franjas,
    alumnos,
    ayuda,
    valoraciones,
    erroresIA,
    acciones: acciones(resumen, temas, alumnos, ayuda, erroresIA),
  };
}

// Búsqueda de ayuda (Aleven y Koedinger; Baker): cuánto se resuelve con pistas
// y cuánto termina en la solución explicada por EDÜKA.
export function calcularAyuda(lista: Consulta[]): Ayuda {
  const conteo = new Map<string, number>();
  const porAlumno = new Map<string, { soluciones: number; pistas: number; sesionId: string }>();
  let resueltoSolo = 0;
  let resueltoPluma = 0;
  for (const consulta of lista) {
    if (consulta.resuelto === true) resueltoSolo += 1;
    // Con una pista EDÜKA no dio la respuesta: un «false» ahí es un error de la etiqueta.
    if (consulta.resuelto === false && consulta.politica !== "pista") resueltoPluma += 1;
    if (!consulta.politica) continue;
    conteo.set(consulta.politica, (conteo.get(consulta.politica) ?? 0) + 1);
    if (consulta.politica === "pista" || consulta.politica === "explicar_solucion") {
      const fila = porAlumno.get(consulta.alumno) ?? { soluciones: 0, pistas: 0, sesionId: consulta.sesionId };
      if (consulta.politica === "pista") fila.pistas += 1;
      else {
        fila.soluciones += 1;
        fila.sesionId = consulta.sesionId;
      }
      porAlumno.set(consulta.alumno, fila);
    }
  }
  return {
    respuestas: [...conteo.values()].reduce((s, n) => s + n, 0),
    porPolitica: [...conteo.entries()]
      .map(([politica, n]) => ({ politica, nombre: NOMBRE_POLITICA[politica] ?? politica, n }))
      .sort((a, b) => b.n - a.n),
    pistas: conteo.get("pista") ?? 0,
    soluciones: conteo.get("explicar_solucion") ?? 0,
    resueltoSolo,
    resueltoPluma,
    alumnosSolucion: [...porAlumno.entries()]
      .filter(([, f]) => f.soluciones > 0)
      .map(([alumno, f]) => ({ alumno, ...f }))
      .sort((a, b) => b.soluciones - a.soluciones),
  };
}

export function calcularValoraciones(lista: Consulta[]): Valoraciones {
  const porTema = new Map<string, { tema: Tema; utiles: number; noUtiles: number }>();
  let utiles = 0;
  let noUtiles = 0;
  for (const consulta of lista) {
    if (!consulta.valoracion) continue;
    const fila = porTema.get(consulta.tema.id) ?? { tema: consulta.tema, utiles: 0, noUtiles: 0 };
    if (consulta.valoracion === 1) {
      utiles += 1;
      fila.utiles += 1;
    } else {
      noUtiles += 1;
      fila.noUtiles += 1;
    }
    porTema.set(consulta.tema.id, fila);
  }
  return {
    utiles,
    noUtiles,
    porTema: [...porTema.values()].sort((a, b) => b.noUtiles - a.noUtiles || b.utiles - a.utiles),
    malas: lista.filter((c) => c.valoracion === -1).sort((a, b) => b.creado.localeCompare(a.creado)),
  };
}

// Errores que la IA detectó en las conversaciones. Los descartados por el docente
// no cuentan; los no revisados se muestran como «sin revisar».
export function calcularErroresIA(lista: Consulta[]): ErroresIA {
  const conError = lista.filter((c) => c.tipoError);
  const vigentes = conError.filter((c) => c.validado !== false);
  const grupos = new Map<string, Consulta[]>();
  for (const consulta of vigentes) {
    const tipo = consulta.tipoError!;
    grupos.set(tipo, [...(grupos.get(tipo) ?? []), consulta]);
  }
  const revisados = conError.filter((c) => c.validado === true || c.validado === false);
  return {
    grupos: [...grupos.entries()]
      .map(([tipo, casos]) => ({
        tipo,
        casos: casos.sort((a, b) => b.creado.localeCompare(a.creado)),
        alumnos: new Set(casos.map((c) => c.alumno)).size,
        confirmados: casos.filter((c) => c.validado === true).length,
      }))
      .sort((a, b) => b.alumnos - a.alumnos || b.casos.length - a.casos.length),
    pendientes: conError.filter((c) => c.validado == null).sort((a, b) => b.creado.localeCompare(a.creado)),
    revisados: revisados.length,
    confirmados: revisados.filter((c) => c.validado === true).length,
    etiquetados: lista.filter((c) => c.vector || c.tipoError || typeof c.resuelto === "boolean").length,
    descartes: conError.filter((c) => c.validado === false).sort((a, b) => b.creado.localeCompare(a.creado)),
  };
}

export function historialRevisado(errores: ErroresIA): Consulta[] {
  const confirmados = errores.grupos.flatMap((grupo) => grupo.casos).filter((consulta) => consulta.validado === true);
  return [...confirmados, ...errores.descartes].sort((a, b) => b.creado.localeCompare(a.creado));
}

export function rotuloRevisionIA(confirmados: number, revisados: number): string {
  if (revisados <= 0) {
    return "Aún no revisaste ningún caso. Con 20 o más revisados sabrás cuánto confiar en la IA.";
  }
  const porcentaje = Math.round((confirmados / revisados) * 100);
  return `Confirmados entre los casos revisados: ${confirmados} de ${revisados} (${porcentaje} %).`;
}

export function controlesRevision(validado: boolean | null | undefined): { deshacer: boolean; etiqueta: string | null } {
  if (validado == null) return { deshacer: false, etiqueta: null };
  return { deshacer: true, etiqueta: validado ? "Confirmado por ti" : "Descartado por ti" };
}

function acciones(resumen: Panel["resumen"], temas: FilaTema[], alumnos: FilaAlumno[], ayuda: Ayuda, erroresIA: ErroresIA): Accion[] {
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

  // Solo errores que el docente confirmó: la IA sin revisar no dispara acciones.
  const confirmado = [...erroresIA.grupos].filter((g) => g.confirmados > 0).sort((a, b) => b.confirmados - a.confirmados)[0];
  if (confirmado) {
    salida.push({
      texto: `Errores de ${confirmado.tipo}: ${confirmado.confirmados} ${confirmado.confirmados === 1 ? "caso confirmado" : "casos confirmados"} por ti en ${confirmado.alumnos} ${confirmado.alumnos === 1 ? "alumno" : "alumnos"}. Buen material para un ejemplo en clase.`,
      ancla: "errores-ia",
    });
  }

  const guiadas = ayuda.pistas + ayuda.soluciones;
  if (guiadas >= 5 && ayuda.soluciones / guiadas >= 0.4) {
    salida.push({
      texto: `En el ${pct(ayuda.soluciones / guiadas)} de los ejercicios guiados EDÜKA terminó explicando la solución. Conviene pedir un intento propio antes de consultar.`,
      ancla: "ayuda",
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
