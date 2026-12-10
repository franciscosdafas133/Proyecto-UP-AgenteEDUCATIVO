// Datos de prueba para que la sala del docente se vea llena. Función pura: recibe
// los alumnos demo y los bancos de la práctica paso a paso, y devuelve las filas.
// El contenido (preguntas, opciones, respuesta correcta, explicación y página) sale
// de los bancos, que vienen del manual: aquí no se escribe ninguna regla.

import { temaPorId } from "./temas";

// Cuentas que se usan para mostrar el agente en vivo: nunca reciben datos de prueba.
export const EXCLUIDOS = new Set(["pluma.a01@alum.up.edu.pe", "pluma.a08@alum.up.edu.pe"]);
export const POR_SECCION = 15;
export const MODELO_PRUEBA = "datos-prueba";

const DIA = 24 * 60 * 60 * 1000;
const MINUTO = 60 * 1000;
const SEMANAS = 8;

export type AlumnoPrueba = { userId: string; correo: string; seccion: string };

export type CasoBanco = {
  pregunta: string;
  reformulacion?: string;
  opciones: string[];
  correcta: number;
  idea: string;
  pagina: number;
  pista?: string;
  error?: string;
};

export type BancoPrueba = { id: string; tema: string; casos: CasoBanco[] };

type Fila = Record<string, unknown>;

export type Lote = {
  sesiones: Fila[];
  turnos: Fila[];
  etiquetas: Fila[];
  pruebas: Fila[];
  practicas: Fila[];
  eventos: Fila[];
  quizzes: Fila[];
  fotos: Fila[];
  alias: { correo: string; nombre: string; apellido: string; codigo: string }[];
};

// Tipo de error por tema, el mismo que usa workflow/arquitectura/material/ejercicios.py.
const TIPO_ERROR: Record<string, string> = {
  estructura: "Párrafo y oración", acentuacion: "Acentuación", coma: "Puntuación", "punto-y-coma": "Puntuación",
  nexos: "Nexos y conectores", "voz-pasiva": "Voz pasiva", letras: "Ortografía de letras", correo: "Registro formal",
  oracion: "Análisis sintáctico", sujeto: "Análisis sintáctico", objetos: "Análisis sintáctico",
  circunstancial: "Análisis sintáctico", predicativos: "Análisis sintáctico",
};

const FORMATO: Record<string, string> = {
  acentuacion: "normativa", letras: "normativa", coma: "puntuacion", "punto-y-coma": "puntuacion",
  oracion: "proposiciones", nexos: "conjunciones", adjetivo: "adjetivos", adverbio: "adverbios",
  sujeto: "sintaxis", objetos: "sintaxis", circunstancial: "sintaxis", predicativos: "sintaxis",
  correo: "redaccion", estructura: "redaccion",
};

// Unos temas concentran más preguntas y cuestan más, para que la portada tenga algo que decir.
const PESO: Record<string, number> = { acentuacion: 6, coma: 4, oracion: 4, verbo: 3, nexos: 3, correo: 2 };
const DIFICULTAD: Record<string, number> = { acentuacion: -0.35, coma: -0.15, oracion: -0.08 };

// Preguntas fuera del manual: alimentan «Lo que el manual no cubre».
const FUERA_DEL_MANUAL = [
  "¿Cómo se cita una página web en formato APA?",
  "¿Cuántas palabras debe tener el trabajo final del curso?",
  "¿Me recomiendas libros para leer en vacaciones?",
  "¿Cómo pongo la sangría francesa en Word?",
  "¿Qué diferencia hay entre una monografía y un ensayo?",
];

const NOMBRES = ["Valeria", "Diego", "Camila", "Mateo", "Lucía", "Sebastián", "Daniela", "Joaquín", "Mariana", "Gabriel",
  "Fernanda", "Nicolás", "Ximena", "Andrés", "Renata", "Adrián", "Antonella", "Emilio", "Paula", "Rodrigo",
  "Alessandra", "Bruno", "Micaela", "Santiago", "Isabella"];
const APELLIDOS = ["Quispe", "Rojas", "Flores", "Vargas", "Mendoza", "Castillo", "Salazar", "Chávez", "Torres", "Ramírez",
  "Huamán", "Paredes", "Gutiérrez", "Córdova", "Espinoza", "Benavides", "Navarro", "Cáceres", "Villanueva", "Aguilar",
  "Medina", "Palacios", "Zegarra", "Valdivia", "Montoya"];

function texto(valor: unknown): string | undefined {
  return typeof valor === "string" && valor.trim() ? valor.trim() : undefined;
}

// Lee los casos de un banco (contenido de practica_bancos). Descarta los que no traen lo necesario.
export function casosDeBanco(contenido: unknown): CasoBanco[] {
  const casos = (contenido as { casos?: unknown })?.casos;
  if (!Array.isArray(casos)) return [];
  const salida: CasoBanco[] = [];
  for (const caso of casos) {
    const p = (caso as { principal?: Record<string, unknown> })?.principal;
    if (!p) continue;
    const pregunta = texto(p.pregunta);
    const idea = texto(p.idea);
    const opciones = Array.isArray(p.opciones) ? p.opciones.filter((o): o is string => typeof o === "string" && !!o.trim()) : [];
    const correcta = Number(p.correcta);
    const pagina = Number(p.pagina);
    if (!pregunta || !idea || opciones.length < 2 || !Number.isInteger(correcta) || !opciones[correcta] || !Number.isFinite(pagina)) continue;
    const errores = Array.isArray(p.errores) ? p.errores : [];
    salida.push({
      pregunta,
      reformulacion: texto(p.reformulacion),
      opciones: opciones.slice(0, 3),
      correcta: Math.min(correcta, 2),
      idea,
      pagina,
      pista: texto(p.pista),
      error: texto((errores[0] as { texto?: unknown })?.texto),
    });
  }
  // Si la correcta quedó fuera de las tres primeras opciones, el caso no sirve como opción múltiple.
  return salida.filter((caso) => caso.correcta < caso.opciones.length);
}

// 15 alumnos demo por sección, en orden de correo, sin las cuentas excluidas.
export function elegirAlumnos(candidatos: AlumnoPrueba[], porSeccion = POR_SECCION): AlumnoPrueba[] {
  const porNombre = new Map<string, AlumnoPrueba[]>();
  for (const alumno of candidatos) {
    const correo = alumno.correo.trim().toLowerCase();
    if (EXCLUIDOS.has(correo)) continue;
    const lista = porNombre.get(alumno.seccion) ?? [];
    if (!lista.some((otro) => otro.userId === alumno.userId)) lista.push({ ...alumno, correo });
    porNombre.set(alumno.seccion, lista);
  }
  return [...porNombre.values()].flatMap((lista) =>
    lista.sort((a, b) => a.correo.localeCompare(b.correo)).slice(0, porSeccion),
  );
}

// Generador pseudoaleatorio con semilla (mulberry32): la misma semilla da los mismos datos.
function crearAzar(semilla: number) {
  let estado = semilla >>> 0;
  return () => {
    estado = (estado + 0x6d2b79f5) >>> 0;
    let t = estado;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

type Azar = () => number;

function elegir<T>(azar: Azar, lista: readonly T[]): T {
  return lista[Math.floor(azar() * lista.length) % lista.length];
}

function ponderado<T extends string>(azar: Azar, pesos: [T, number][]): T {
  const total = pesos.reduce((suma, [, peso]) => suma + peso, 0);
  let corte = azar() * total;
  for (const [valor, peso] of pesos) {
    corte -= peso;
    if (corte <= 0) return valor;
  }
  return pesos[pesos.length - 1][0];
}

function entre(valor: number, minimo: number, maximo: number) {
  return Math.min(maximo, Math.max(minimo, valor));
}

const LETRAS = ["a", "b", "c"] as const;

type Perfil = "apoyo" | "pistas" | "regular";

export function generarDatos(opciones: {
  alumnos: AlumnoPrueba[];
  bancos: BancoPrueba[];
  cursoId: string;
  ahora: Date;
  semilla?: number;
  conAlias?: Set<string>;
  codigosUsados?: Set<string>;
  uuid?: () => string;
}): Lote {
  const azar = crearAzar(opciones.semilla ?? 20261209);
  const uuid = opciones.uuid ?? (() => crypto.randomUUID());
  const ahora = opciones.ahora.getTime();
  const bancos = opciones.bancos.filter((banco) => banco.casos.length > 0 && temaPorId(banco.tema));
  const lote: Lote = { sesiones: [], turnos: [], etiquetas: [], pruebas: [], practicas: [], eventos: [], quizzes: [], fotos: [], alias: [] };
  if (bancos.length === 0 || opciones.alumnos.length === 0) return lote;
  // Las preguntas al tutor tocan todos los temas (los que no tienen peso, poco); las
  // prácticas se concentran en los temas con peso, como en un curso real: así ningún
  // tema suelto con una sola práctica pasa por «el más difícil».
  // El peso es del tema y se reparte entre sus bancos (verbo tiene tres; acentuación, uno).
  const bancosDeTema = new Map<string, number>();
  for (const banco of bancos) bancosDeTema.set(banco.tema, (bancosDeTema.get(banco.tema) ?? 0) + 1);
  const sorteo = (lista: BancoPrueba[], resto: number) => {
    const pesos = lista.map((banco) => [banco, (PESO[banco.tema] ?? resto) / bancosDeTema.get(banco.tema)!] as const);
    const total = pesos.reduce((suma, [, peso]) => suma + peso, 0);
    return (): BancoPrueba => {
      let corte = azar() * total;
      for (const [banco, peso] of pesos) {
        corte -= peso;
        if (corte <= 0) return banco;
      }
      return lista[lista.length - 1];
    };
  };
  const elegirBanco = sorteo(bancos, 0.4);
  const conPeso = bancos.filter((banco) => PESO[banco.tema]);
  const elegirPractica = conPeso.length > 0 ? sorteo(conPeso, 0) : elegirBanco;
  // Más actividad en las semanas recientes: un tercio cae en los últimos 7 días.
  const momento = (maxDias = SEMANAS * 7) => {
    const dias = Math.floor(maxDias * azar() * azar());
    return ahora - dias * DIA - Math.floor((1 + azar() * 11) * 60) * MINUTO;
  };
  const iso = (ms: number) => new Date(ms).toISOString();
  const usados = new Set(opciones.codigosUsados ?? []);

  // Dos alumnos por sección necesitan apoyo y otros dos piden ayuda sin intentar.
  const perfiles = new Map<string, Perfil>();
  const porSeccion = new Map<string, AlumnoPrueba[]>();
  for (const alumno of opciones.alumnos) porSeccion.set(alumno.seccion, [...(porSeccion.get(alumno.seccion) ?? []), alumno]);
  for (const lista of porSeccion.values()) {
    const mezcla = [...lista].sort(() => azar() - 0.5);
    mezcla.forEach((alumno, i) => perfiles.set(alumno.userId, i < 2 ? "apoyo" : i < 4 ? "pistas" : "regular"));
  }

  opciones.alumnos.forEach((alumno, indice) => {
    const perfil = perfiles.get(alumno.userId) ?? "regular";
    const habilidad = perfil === "apoyo" ? 0.2 + azar() * 0.15 : 0.72 + azar() * 0.23;
    const acierta = (tema: string) => azar() < entre(habilidad + (DIFICULTAD[tema] ?? 0), 0.05, 0.97);
    const nuevaSesion = (inicio: number) => {
      const id = uuid();
      lote.sesiones.push({ id, curso_id: opciones.cursoId, user_id: alumno.userId, inicio: iso(inicio) });
      return id;
    };

    // 1. Conversaciones con el tutor.
    const conversaciones = 2 + Math.floor(azar() * 3);
    for (let c = 0; c < conversaciones; c += 1) {
      const inicio = momento();
      const sesion = nuevaSesion(inicio);
      const preguntas = 1 + Math.floor(azar() * 3);
      for (let j = 0; j < preguntas; j += 1) {
        const t = inicio + j * 4 * MINUTO;
        const pregunta = uuid();
        const respuesta = uuid();
        const fuera = azar() < 0.07;
        const banco = elegirBanco();
        const caso = elegir(azar, banco.casos);
        const politica = fuera ? "no_tengo_soporte" : ponderado(azar, perfil === "pistas"
          ? [["explicar_solucion", 55], ["pista", 20], ["explicar", 25]]
          : [["explicar", 55], ["pista", 30], ["explicar_solucion", 15]]);
        const textoAlumno = fuera ? elegir(azar, FUERA_DEL_MANUAL) : (azar() < 0.6 && caso.reformulacion) || caso.pregunta;
        const textoTutor = fuera
          ? "Ese tema no está en el material del curso. Consúltalo con tu docente.\n\nFuente: ninguna."
          : `${politica === "pista" ? caso.pista ?? "Fíjate en la regla del manual antes de responder." : caso.idea}\n\nFuente: material del curso (p. ${caso.pagina}).`;
        const valoracion = azar() < 0.3 ? (azar() < (banco.tema === "acentuacion" ? 0.6 : 0.85) ? 1 : -1) : null;
        lote.turnos.push({
          id: pregunta, sesion_id: sesion, rol: "user", texto_anonimizado: textoAlumno, paginas_recuperadas: [],
          creado: iso(t), politica: null, valoracion, pregunta_id: null, latencia_ms: null,
        });
        lote.turnos.push({
          id: respuesta, sesion_id: sesion, rol: "assistant", texto_anonimizado: textoTutor,
          paginas_recuperadas: { pregunta_id: pregunta, citados: fuera ? [] : [{ page: caso.pagina }], recuperados: fuera ? [] : [{ page: caso.pagina }] },
          creado: iso(t + 20_000), politica, valoracion: null, pregunta_id: pregunta, latencia_ms: 2500 + Math.floor(azar() * 4000),
        });
        const conError = !fuera && azar() < 0.3 + (DIFICULTAD[banco.tema] ? 0.25 : 0);
        const tipo = conError ? TIPO_ERROR[banco.tema] ?? "Categorías gramaticales" : null;
        const revision = tipo ? azar() : 1;
        const validado = revision < 0.3 ? true : revision < 0.4 ? false : null;
        lote.etiquetas.push({
          turno_id: pregunta, modo: azar() < 0.5 ? "saber" : "hacer", tipo_error: tipo,
          detalle: tipo ? caso.error ?? null : null,
          resuelto: politica === "explicar_solucion" ? false : politica === "pista" ? azar() < 0.6 : null,
          fuera_material: fuera, modelo: MODELO_PRUEBA, creado: iso(t + 60 * MINUTO),
          validado, validado_en: validado === null ? null : iso(t + DIA),
        });
      }
    }

    // 2. Prácticas de opción múltiple en el chat (una sesión cada una).
    const pruebas = 1 + Math.floor(azar() * 2) + (perfil === "apoyo" ? 1 : 0);
    for (let k = 0; k < pruebas; k += 1) {
      const banco = elegirPractica();
      const tema = temaPorId(banco.tema)!;
      const inicio = momento();
      const sesion = nuevaSesion(inicio);
      const pedido = uuid();
      lote.turnos.push({
        id: pedido, sesion_id: sesion, rol: "user", texto_anonimizado: `Quiero practicar ${tema.nombre}`, paginas_recuperadas: [],
        creado: iso(inicio), politica: null, valoracion: null, pregunta_id: null, latencia_ms: null,
      });
      lote.turnos.push({
        id: uuid(), sesion_id: sesion, rol: "assistant", texto_anonimizado: `Vamos con una práctica de ${tema.nombre}.\n\nFuente: material del curso (p. ${tema.desde}).`,
        paginas_recuperadas: { pregunta_id: pedido, citados: [{ page: tema.desde }], recuperados: [{ page: tema.desde }] },
        creado: iso(inicio + 15_000), politica: "quiz", valoracion: null, pregunta_id: pedido, latencia_ms: 3000,
      });
      const items = Array.from({ length: 4 }, (_, n) => {
        const caso = banco.casos[n % banco.casos.length];
        const correcta = LETRAS[caso.correcta];
        const bien = acierta(banco.tema);
        const otras = LETRAS.slice(0, caso.opciones.length).filter((letra) => letra !== correcta);
        return {
          enunciado: caso.pregunta,
          opciones: Object.fromEntries(caso.opciones.map((opcion, i) => [LETRAS[i], opcion])),
          correcta,
          elegida: bien || otras.length === 0 ? correcta : elegir(azar, otras),
          por_que: caso.idea,
        };
      });
      const fecha = iso(inicio + 5 * MINUTO);
      lote.pruebas.push({
        sesion_id: sesion,
        estado: { tema: tema.nombre, fecha, indice: items.length, aciertos: items.filter((i) => i.elegida === i.correcta).length, preguntas: items },
        actualizado: fecha, version: 1,
      });
    }

    // 3. Práctica paso a paso.
    const pasoAPaso = (azar() < 0.7 ? 1 : 2) + (perfil === "pistas" ? 1 : 0);
    for (let k = 0; k < pasoAPaso; k += 1) {
      const banco = elegirPractica();
      const id = uuid();
      let t = momento();
      const creado = t;
      const evento = (e: Fila) => {
        t += MINUTO + Math.floor(azar() * 2 * MINUTO);
        lote.eventos.push({ practica_id: id, creado: iso(t), revelo: false, ms: 800 + Math.floor(azar() * 3000), clasificador: null, resultado: null, rama: null, ...e });
      };
      const clasificador = () => ponderado(azar, [["llm", 85], ["palabras", 10], ["regla", 5]]);
      evento({ fase: "principal", caso: 0, accion: "iniciar", rama: "inicio", nivel: 0 });
      const casos = Math.min(banco.casos.length, 3);
      let ultimo = 0;
      for (let caso = 0; caso < casos; caso += 1) {
        ultimo = caso;
        if (perfil === "pistas") {
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda", nivel: 1 });
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda_bloqueada", nivel: 1 });
          evento({ fase: "principal", caso, accion: "responder", rama: "vaga", nivel: 1, clasificador: clasificador() });
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda", nivel: 3 });
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda", nivel: 4 });
          if (azar() < 0.5) evento({ fase: "principal", caso, accion: "ayuda", rama: "ultimo_recurso", nivel: 4 });
          evento({ fase: "principal", caso, accion: "responder", rama: "analogia_ok", nivel: 4, resultado: "con_material", clasificador: clasificador() });
        } else if (acierta(banco.tema)) {
          evento({ fase: "principal", caso, accion: "responder", rama: "completa", nivel: azar() < 0.5 ? 0 : 1, resultado: "construida", clasificador: clasificador() });
          if (azar() < 0.5) evento({ fase: "comprobacion", caso, accion: "responder", rama: "completa", nivel: 0, resultado: "comprobada", clasificador: clasificador() });
        } else {
          evento({ fase: "principal", caso, accion: "responder", rama: "parcial", nivel: 1, clasificador: clasificador() });
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda", nivel: 2 });
          evento({ fase: "principal", caso, accion: "responder", rama: "error", nivel: 2, clasificador: clasificador() });
          evento({ fase: "principal", caso, accion: "ayuda", rama: "ayuda", nivel: 3 });
          if (azar() < 0.25) evento({ fase: "principal", caso, accion: "saltar", rama: "saltar", nivel: 0, resultado: "para_repasar" });
          else evento({ fase: "principal", caso, accion: "responder", rama: "completa", nivel: 3, resultado: azar() < 0.5 ? "construida" : "con_material", clasificador: clasificador() });
        }
      }
      const terminado = azar() < 0.7;
      lote.practicas.push({
        id, user_id: alumno.userId, curso_id: opciones.cursoId, tema: banco.tema, banco_id: banco.id,
        estado: { caso: ultimo, fase: "principal", nivel: 0, terminado }, terminado, de_demo: true,
        creado: iso(creado), actualizado: iso(t),
      });
    }

    // 4. Quiz práctico: la mitad de los alumnos entregó uno.
    if (azar() < 0.5) {
      const temas = [...new Map(Array.from({ length: 3 }, () => elegirPractica()).map((banco) => [banco.tema, banco])).values()];
      const inicio = momento();
      const respuestas: Record<string, Record<string, string>> = {};
      const resultados = Array.from({ length: 6 }, (_, n) => {
        const banco = temas[n % temas.length];
        const caso = banco.casos[n % banco.casos.length];
        const idItem = `q${n + 1}`;
        const omitido = azar() < 0.08;
        const fraccion = omitido ? 0 : acierta(banco.tema) ? 1 : azar() < 0.4 ? 0.5 : 0;
        if (!omitido) respuestas[idItem] = { r: caso.opciones[caso.correcta] };
        return {
          id: idItem, tema: banco.tema, formato: FORMATO[banco.tema] ?? "eleccion", puntos: 2.5 * fraccion, maximo: 2.5,
          tipoError: TIPO_ERROR[banco.tema] ?? "Categorías gramaticales", fraccion, mal: [], faltas: [],
          explicacion: omitido ? "La respuesta está en blanco." : caso.idea,
        };
      });
      const vistas = resultados.map((r, n) => {
        const banco = temas[n % temas.length];
        return { id: r.id, tema: r.tema, formato: r.formato, enunciado: banco.casos[n % banco.casos.length].pregunta, texto: "",
          campos: [{ id: "r", etiqueta: "Respuesta", opciones: [] }] };
      });
      const nombres = temas.map((banco) => temaPorId(banco.tema)!.nombre);
      lote.quizzes.push({
        id: uuid(), user_id: alumno.userId, curso_id: opciones.cursoId, titulo: `Quiz: ${nombres.join(", ")}`,
        estado: {
          secciones: [{ titulo: "Preguntas", puntos: 15, items: vistas.map(({ campos: _c, ...item }) => item) }],
          tiempos: [15, 20, 25], vistas, respuestas, posicion: resultados.length - 1, restante: null, finaliza: null,
          resultados, entregado: true,
        },
        terminado: true, de_prueba: true, creado: iso(inicio), actualizado: iso(inicio + 18 * MINUTO),
      });
    }

    // 5. Textos manuscritos: solo cuentan los últimos 7 días.
    if (azar() < 0.45) {
      const estado = ponderado(azar, [["primera", 45], ["corregida", 25], ["ilegible", 10], ["pendiente", 10], ["fallo_lectura", 10]]);
      const errores = estado === "primera" || estado === "corregida"
        ? Array.from({ length: 1 + Math.floor(azar() * 3) }, () => {
          const banco = elegirBanco();
          return { tema: banco.tema, tipo: TIPO_ERROR[banco.tema] ?? "Categorías gramaticales" };
        })
        : [];
      lote.fotos.push({
        id: uuid(), user_id: alumno.userId, curso_id: opciones.cursoId, comprobante: uuid().replace(/-/g, ""),
        estado, errores, de_prueba: true, creado: iso(momento(7)),
      });
    }

    // 6. Nombre y código ficticios, solo si el alumno no tiene uno.
    if (!opciones.conAlias?.has(alumno.correo)) {
      let codigo = "";
      do codigo = `000${String(200000 + Math.floor(azar() * 799999)).padStart(6, "0")}`;
      while (usados.has(codigo));
      usados.add(codigo);
      lote.alias.push({
        correo: alumno.correo,
        nombre: NOMBRES[indice % NOMBRES.length],
        apellido: `${APELLIDOS[(indice * 7) % APELLIDOS.length]} ${APELLIDOS[(indice * 3 + 5) % APELLIDOS.length]}`,
        codigo,
      });
    }
  });
  return lote;
}
