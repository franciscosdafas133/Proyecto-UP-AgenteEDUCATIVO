import { AsyncLocalStorage } from "node:async_hooks";
import { execFile, spawn, type ChildProcess } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { entornoPython } from "@/lib/entorno-python";
import { leerRespuestaChat, NDJSON_CHAT } from "@/lib/flujo-chat";
import { VERSION_AVISO } from "@/lib/perfil";
import { cupoChat } from "@/lib/pluma-proceso";
import { asegurarServidor } from "@/lib/pluma-servicio";
import { cupoPractica } from "@/lib/practica";
import { trasReemplazo } from "@/lib/reemplazo";
import { cupoDe } from "@/lib/semaforo";
import { pedirConEspera } from "@/lib/semaforo-cliente";
import { apagarDoble, estado } from "./doble";

// Una clase entera a la vez: cada alumno trabaja un ejercicio en el chat (lo plantea y lo responde), avanza una
// práctica guiada y entrega un quiz con una redacción, todo al mismo tiempo. Son reales la página (rutas, cola y
// cliente) y servidor_pluma.py con el flujo de producción; la base es un doble en memoria y OpenAI, un servidor
// local (simulador_carga.py). No usa red ni saldo. Sin CARGA se salta.
//   CARGA=30 PLUMA_PYTHON=../.venv/bin/python npx vitest run lib/pruebas/carga.test.ts
const ALUMNOS = Number(process.env.CARGA ?? 0);
const MATERIAL = path.resolve(__dirname, "../../../workflow/arquitectura/material");
const BD_MS = 40;

vi.mock("@/lib/supabase/server", () => ({ createClient: async () => base }));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => base }));

const dormir = (ms: number) => new Promise((r) => setTimeout(r, ms));

// ---------- Base en memoria ----------

type Fila = Record<string, unknown>;
const tablas: Record<string, Fila[]> = {};
const pruebas = new Map<unknown, { estado: unknown; version: number }>();
const sesionDe = new AsyncLocalStorage<string>();
let orden = 0;

function tabla(nombre: string) {
  const filtros: [string, unknown][] = [];
  let accion = (filas: Fila[]) => filas;
  let campo = "";
  let tope = Infinity;
  const correr = async () => {
    await dormir(BD_MS);
    const filas = (tablas[nombre] ??= []).filter((fila) => filtros.every(([clave, valor]) => fila[clave] === valor));
    if (campo) filas.sort((a, b) => Number(b[campo]) - Number(a[campo]));
    return structuredClone(accion(filas.slice(0, tope)));
  };
  const poner = (fila: Fila) => {
    accion = () => {
      const nueva = { id: crypto.randomUUID(), version: 1, creado: orden += 1, ...fila };
      tablas[nombre].push(nueva);
      return [nueva];
    };
    return nodo;
  };
  const una = async () => ({ data: (await correr())[0] ?? null, error: null });
  const nodo = {
    select: () => nodo,
    eq: (clave: string, valor: unknown) => { filtros.push([clave, valor]); return nodo; },
    order: (clave: string) => { campo ||= clave; return nodo; },
    limit: (n: number) => { tope = n; return nodo; },
    insert: poner,
    upsert: poner,
    update: (cambios: Fila) => { accion = (filas) => filas.map((fila) => Object.assign(fila, cambios)); return nodo; },
    single: una,
    maybeSingle: una,
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      correr().then((data) => ({ data, count: data.length, error: null })).then(ok, mal),
  };
  return nodo;
}

const base = {
  auth: { getUser: async () => { await dormir(BD_MS); return { data: { user: { id: sesionDe.getStore() } } }; } },
  from: tabla,
  rpc: async (nombre: string, datos: Record<string, unknown> = {}) => {
    await dormir(BD_MS);
    if (nombre === "guardar_prueba_servidor") {
      pruebas.set(datos.p_sesion, { estado: datos.p_estado, version: (pruebas.get(datos.p_sesion)?.version ?? 0) + 1 });
    }
    return { data: nombre.startsWith("reservar_uso") ? true : pruebas.get(datos.p_sesion) ?? null, error: null };
  },
};

// ---------- Lo que hace cada alumno ----------

const medido = {
  chat: 0, practica: 0, entrega: 0, rechazos: 0,
  // Lo que se hizo de verdad: los respaldos son lo que falta para el total esperado.
  juez: 0, detector: 0, clasificador: 0,
  primeraPalabra: [] as number[], corrector: [] as number[], enCola: 0, fallos: [] as string[],
};

async function pedir(ruta: string, cuerpo: unknown, cabeceras: Record<string, string> = {}) {
  let espero = false;
  const res = await pedirConEspera(ruta, {
    method: "POST", headers: { "Content-Type": "application/json", ...cabeceras }, body: JSON.stringify(cuerpo),
  }, (puesto) => { espero ||= puesto !== null; });
  if (espero) medido.enCola += 1;
  if (res.status !== 200) {
    medido.rechazos += 1;
    throw new Error(`${ruta} ${res.status}: ${await res.text()}`);
  }
  return res;
}

const comprobar = (condicion: unknown, queja: string) => { if (!condicion) throw new Error(queja); };

async function chat(i: number) {
  const sesionId = crypto.randomUUID();
  const mensaje = async (content: string) => {
    const inicio = performance.now();
    const res = await pedir("/api/chat", { messages: [{ role: "user", content }], sesionId }, { Accept: NDJSON_CHAT });
    let texto = "";
    const fin = await leerRespuestaChat(res.body!, (trozo) => {
      if (!texto) medido.primeraPalabra.push(performance.now() - inicio);
      texto = trasReemplazo(texto + trozo);
    });
    comprobar(fin.estado === "ok" && fin.persistencia === "guardada", `chat ${i}: ${JSON.stringify(fin)}`);
    const casos = [...texto.matchAll(/caso (\d+)/g)].map((m) => Number(m[1]));
    comprobar(casos.length && casos.every((caso) => caso === i), `chat ${i}: le llegó otra respuesta: ${texto}`);
    const guardado = pruebas.get(sesionId)?.estado as { agente?: { ejercicio?: Fila } } | undefined;
    return { texto, ejercicio: guardado?.agente?.ejercicio ?? {} };
  };

  const abre = await mensaje(`¿Está bien escrita esta oración? «El arbol del caso ${i} creció mucho»`);
  const errores = (abre.ejercicio.errores ?? []) as { correccion: string }[];
  if (errores.some((e) => e.correccion === "árbol")) medido.detector += 1;

  const responde = await mensaje(`En el caso ${i} yo le pondria una tilde en la primera sílaba, porque suena más fuerte`);
  // El modelo simulado diría «incorrecta»; el avance solo lo da el veredicto del juez.
  if (responde.ejercicio.avances === 1 && responde.ejercicio.fallidos === 0) medido.juez += 1;
  if (responde.texto.includes("detalle de tildes")) medido.detector += 1;
  medido.chat += 1;
}

async function practica() {
  let { practicaId, version } = await (await pedir("/api/practica", { accion: "iniciar", temaId: "coma" })).json();
  for (const texto of ["Va una coma después del nombre", "Porque le habla directamente a esa persona"]) {
    const inicio = performance.now();
    const paso = await (await pedir("/api/practica", {
      accion: "responder", temaId: "coma", practicaId, version, operacion: crypto.randomUUID(), texto,
    })).json();
    medido.corrector.push(performance.now() - inicio);
    comprobar(paso.vista?.mensajes?.length, "práctica: sin respuesta");
    ({ practicaId, version } = paso);
  }
  medido.clasificador += tablas.practica_eventos
    .filter((e) => e.practica_id === practicaId && e.accion === "responder" && e.clasificador === "llm").length;
  medido.practica += 1;
}

const PLURAL = { id: "plural", tema: "sustantivo", formato: "texto", enunciado: "Escribe el plural.", texto: "examen",
  campos: [{ id: "0", etiqueta: "Plural", opciones: [] }] };
const PARRAFO = { id: "parrafo", tema: "coma", formato: "redaccion", enunciado: "Escribe un párrafo con comas.", texto: "",
  campos: [{ id: "respuesta", etiqueta: "Tu redacción", opciones: [] }] };

function quizAbierto(usuario: string) {
  const id = crypto.randomUUID();
  tablas.quiz_intentos.push({
    id, user_id: usuario, titulo: "Quiz", version: 1, terminado: false,
    estado: {
      secciones: [{ titulo: "Quiz", puntos: 4, items: [
        { ...PLURAL, revision: "abierta", soluciones: [{ "0": "exámenes" }], explicacion: "Conserva la sílaba tónica." },
        { ...PARRAFO, rubrica: ["Usa la coma en enumeraciones.", "Separa el vocativo.", "Cierra la idea."], explicacion: "Revisa la coma." },
      ] }],
      tiempos: [15, 20, 30], vistas: [PLURAL, PARRAFO], respuestas: {}, posicion: 0, restante: 900_000,
      finaliza: Date.now() + 900_000, resultados: null, entregado: false, pausas: 0,
    },
  });
  return id;
}

async function entrega(i: number, usuario: string) {
  const id = quizAbierto(usuario);
  const inicio = performance.now();
  const vista = await (await pedir("/api/quiz", {
    accion: "entregar", id, posicion: 1, version: 1,
    respuestas: { plural: { "0": "exámenes" },
      parrafo: { respuesta: `Compré ${i} lápices, cuadernos y tambien un libro. Amigos, vengan a verlo.` } },
  })).json();
  medido.corrector.push(performance.now() - inicio);
  // Sin lugar, la entrega vuelve con 200 y sin corregir: también es un rechazo.
  if (!vista.resultados) medido.rechazos += 1;
  const [plural, parrafo] = vista.resultados ?? [];
  comprobar(plural?.fraccion === 1 && parrafo && !parrafo.pendiente && parrafo.fraccion > 0,
    `entrega ${i}: ${JSON.stringify(vista.resultados)}`);
  if (parrafo.faltas.some((falta: { correcta: string }) => falta.correcta === "también")) medido.detector += 1;
  medido.entrega += 1;
}

const alumno = (i: number) => sesionDe.run(`alumno-${i}`, () => Promise.all(
  [practica(), chat(i), entrega(i, `alumno-${i}`)].map((parte) => parte.catch((e: Error) => { medido.fallos.push(e.message); })),
));

// ---------- Medición ----------

const segundos = (ms: number) => (ms / 1000).toFixed(1);
function mediana(valores: number[]) {
  const orden = [...valores].sort((a, b) => a - b);
  return orden[Math.floor(orden.length / 2)] ?? 0;
}

async function proceso() {
  const { stdout } = await promisify(execFile)("ps", ["-o", "rss=,time=", "-p", String(estado().hijo!.pid)]);
  const [rss, tiempo] = stdout.trim().split(/\s+/);
  return { mb: Math.round(Number(rss) / 1024), cpu: tiempo.split(":").reduce((total, parte) => total * 60 + Number(parte), 0) };
}

let simulador: ChildProcess;

async function lanzarSimulador(): Promise<string> {
  simulador = spawn(process.env.PLUMA_PYTHON ?? "python3", [path.join(MATERIAL, "simulador_carga.py")], {
    stdio: ["pipe", "pipe", "inherit"], env: entornoPython(process.env),
  });
  return new Promise((resolve, reject) => {
    simulador.on("error", reject);
    simulador.on("exit", (codigo) => reject(new Error(`simulador: ${codigo}`)));
    simulador.stdout!.on("data", (dato: Buffer) => {
      const puerto = /PUERTO (\d+)/.exec(String(dato))?.[1];
      if (puerto) resolve(`http://127.0.0.1:${puerto}`);
    });
  });
}

describe.skipIf(!ALUMNOS)("una clase a la vez", () => {
  const avisos: string[] = [];

  beforeAll(async () => {
    // Nada sale a la red: OpenAI es local y con clave falsa, y Python no recibe la dirección de la base.
    for (const clave of ["SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_SECRET_KEY", "RAE_API_KEY"]) delete process.env[clave];
    Object.assign(process.env, {
      PLUMA_SERVIDOR: "1", PLUMA_SERVIDOR_SCRIPT: path.join(MATERIAL, "servidor_pluma.py"),
      PLUMA_FLUJO: "agente", PLUMA_PROVEEDOR: "openai", PLUMA_SIN_RED: "0",
      PLUMA_OPENAI_URL: await lanzarSimulador(), OPENAI_API_KEY: "clave-de-prueba",
      QUIZ_CLAVE_RESPUESTAS: "clave-de-prueba-quiz",
    });
    const rutas: Record<string, (req: Request) => Promise<Response>> = {
      "/api/chat": (await import("@/app/api/chat/route")).POST,
      "/api/practica": (await import("@/app/api/practica/route")).POST,
      "/api/quiz": (await import("@/app/api/quiz/route")).POST,
    };
    const red = globalThis.fetch;
    vi.stubGlobal("fetch", (url: string, opciones?: RequestInit) =>
      rutas[url] ? rutas[url](new Request(`https://eduka.local${url}`, opciones)) : red(url, opciones));
    vi.spyOn(console, "error").mockImplementation((...partes) => { avisos.push(partes.join(" ")); });
    await asegurarServidor();
    estado().hijo!.stderr!.on("data", (dato: Buffer) => avisos.push(...String(dato).split("\n")));
  }, 60_000);

  afterAll(() => {
    apagarDoble();
    simulador?.stdin?.end();
    vi.unstubAllGlobals();
  });

  it(`${ALUMNOS} alumnos usan el chat, la práctica y el quiz al mismo tiempo`, async () => {
    const n = ALUMNOS;
    tablas.cursos = [{ id: "curso" }];
    tablas.quiz_intentos = [];
    tablas.practica_eventos = [];
    tablas.perfiles = Array.from({ length: n }, (_, i) => ({
      user_id: `alumno-${i + 1}`, rol: "alumno", es_demo: false,
      consentimiento_en: "2026-12-06T00:00:00Z", consentimiento_version: VERSION_AVISO,
    }));
    const antes = await proceso();
    const pico = { mb: antes.mb, chat: 0, practica: 0 };
    const reloj = setInterval(async () => {
      pico.chat = Math.max(pico.chat, cupoChat.enCurso());
      pico.practica = Math.max(pico.practica, cupoPractica.enCurso());
      pico.mb = Math.max(pico.mb, (await proceso()).mb);
    }, 250);
    const inicio = performance.now();
    await Promise.all(Array.from({ length: n }, (_, i) => alumno(i + 1)));
    const total = performance.now() - inicio;
    clearInterval(reloj);
    const despues = await proceso();

    const { primeraPalabra, corrector, fallos } = medido;
    // por_palabras: respuestas de la práctica que se quedaron sin el veredicto del modelo. Antes las calificaba una
    // regla de palabras; ahora vuelven con «No pude revisar tu respuesta» y sin clasificador en el evento.
    const linea = `CARGA chat=${medido.chat}/${n} practica=${medido.practica}/${n} entrega=${medido.entrega}/${n} `
      + `rechazos=${medido.rechazos} sin_juez=${n - medido.juez} sin_detector=${3 * n - medido.detector} `
      + `por_palabras=${2 * n - medido.clasificador}`;
    process.stdout.write([
      linea,
      `Primera palabra del chat: mediana ${segundos(mediana(primeraPalabra))} s, peor ${segundos(Math.max(0, ...primeraPalabra))} s `
        + `(${primeraPalabra.length} mensajes)`,
      `Práctica y entrega corregidas: mediana ${segundos(mediana(corrector))} s, peor ${segundos(Math.max(0, ...corrector))} s`,
      `A la vez: ${pico.chat} chats y ${pico.practica} de práctica y quiz; ${medido.enCola} pedidos esperaron en la cola`,
      `Servidor de Python: ${antes.mb} MB al empezar, ${pico.mb} MB como máximo, ${(despues.cpu - antes.cpu).toFixed(1)} s de CPU en ${segundos(total)} s`,
      ...fallos.slice(0, 5), ...new Set(fallos.length ? avisos.filter((a) => a && !a.startsWith("agente:")) : []), "",
    ].join("\n"));

    expect(fallos).toEqual([]);
    expect(linea).toBe(`CARGA chat=${n}/${n} practica=${n}/${n} entrega=${n}/${n} rechazos=0 sin_juez=0 sin_detector=0 por_palabras=0`);
    // Si no coincidieron, la línea no diría nada sobre atenderlos a la vez.
    expect(pico.chat).toBe(Math.min(n, cupoDe("PLUMA_CUPO_CHAT")));
  }, 300_000);
});
