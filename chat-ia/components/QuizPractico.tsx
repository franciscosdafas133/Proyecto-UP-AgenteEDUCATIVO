"use client";

import { useEffect, useImperativeHandle, useRef, useState, type Ref } from "react";
import { faltaAviso } from "@/lib/aviso-cliente";
import { desfaseServidor, limpiarRespuestas, modoDelPedido, restanteQuiz, simulacros, type EstadoQuiz, type ItemQuiz, type RespuestasQuiz, type VistaQuiz } from "@/lib/quiz-practico";
import { pedirConEspera, textoEspera } from "@/lib/semaforo-cliente";
import { TEMAS, temaPorId } from "@/lib/temas";
import { ResultadoGrupos } from "./AnalisisGrupos";
import RespuestaQuiz, { ImagenQuiz, etiquetaOpcion } from "./RespuestaQuiz";
import FotoManuscrita from "./FotoManuscrita";
import { BotonSugerencia } from "./Sugerencia";
import "./pluma.css";
import "./practica.css";
import "./quiz.css";

type Pasado = { id: string; titulo: string; terminado: boolean };

// armar() solo elige del banco de los solucionarios; tarda unos segundos (más si el servidor recién arranca
// y descarga el banco). El servidor no informa el avance, así que el texto sigue al tiempo.
const PASOS_ARMADO: [number, string][] = [
  [0, "Eligiendo ejercicios del banco del curso…"],
  [8, "Cargando el banco de ejercicios…"],
  [30, "Está tardando más de lo normal. Si no carga, vuelve a intentarlo en un momento."],
];

function PreparandoQuiz() {
  const [segundos, setSegundos] = useState(0);
  useEffect(() => {
    const inicio = Date.now();
    const id = window.setInterval(() => setSegundos(Math.floor((Date.now() - inicio) / 1000)), 1000);
    return () => window.clearInterval(id);
  }, []);
  const paso = PASOS_ARMADO.filter(([desde]) => segundos >= desde).at(-1)?.[1] ?? PASOS_ARMADO[0][1];
  return <div className="quiz-preparando" role="status" aria-live="polite">
    <div className="quiz-preparando-barra" aria-hidden="true"><span /></div>
    <p>{paso}</p>
    <small>{segundos} s</small>
  </div>;
}
type BorradorSugerencia = { texto: string; solicitudId: string | null };
const BORRADOR_VACIO: BorradorSugerencia = { texto: "", solicitudId: null };

function SugerenciaPregunta({ quizId, item, borrador, onBorrador }: {
  quizId: string;
  item: ItemQuiz;
  borrador: BorradorSugerencia;
  onBorrador: (texto: string, solicitudId: string | null) => void;
}) {
  return <div className="quiz-sugerencia">
    <BotonSugerencia
      contexto={{ pantalla: "quiz", quizId, preguntaId: item.id, tema: item.tema }}
      etiqueta="¿Ves un error en esta pregunta?"
      variante="secundario"
      borrador={borrador.texto}
      solicitudId={borrador.solicitudId}
      onBorrador={onBorrador}
    />
  </div>;
}

type Accion = "guardar" | "pausar" | "entregar";
type Envio = { accion: Accion | "borrador"; id: string; respuestas: RespuestasQuiz; posicion: number; version: number };
const ESPERA_REINTENTO_MS = 2_000;
const ESPERA_MAXIMA_MS = 30_000;
const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 });

export default function QuizPractico({ pedido, idInicial, onSalir, guardarAlCerrar, onContexto }: {
  pedido: string;
  idInicial?: string;
  onSalir: () => void;
  guardarAlCerrar?: Ref<() => void>;
  onContexto?: (ctx: { quizId?: string; preguntaId?: string; tema?: string }) => void;
}) {
  const [modo, setModo] = useState(modoDelPedido(pedido));
  const [temas, setTemas] = useState<string[]>([]);
  const [historial, setHistorial] = useState<Pasado[]>([]);
  const [proxima, setProxima] = useState<string | null>(null);
  const [errorHistorial, setErrorHistorial] = useState(false);
  const [vista, setVista] = useState<VistaQuiz | null>(null);
  const [respuestas, setRespuestas] = useState<RespuestasQuiz>({});
  const [minutos, setMinutos] = useState(0);
  const [ahora, setAhora] = useState(() => Date.now());
  const [desfase, setDesfase] = useState(0);
  const [ocupado, setOcupado] = useState(false);
  const [armando, setArmando] = useState(false);
  const [boton, setBoton] = useState("");
  const [error, setError] = useState("");
  const [sinGuardar, setSinGuardar] = useState(false);
  // Puesto en la cola cuando el servidor está lleno (null: no espera).
  const [puesto, setPuesto] = useState<number | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const [avisoSalida, setAvisoSalida] = useState(false);
  // Conserva borradores por pregunta para recuperarlos en Resultados si vence el tiempo.
  const [borradoresSugerencia, setBorradoresSugerencia] = useState<Record<string, BorradorSugerencia>>({});
  const borradorSugerenciaDe = (quizId: string, preguntaId: string) =>
    borradoresSugerencia[`${quizId}:${preguntaId}`] ?? BORRADOR_VACIO;
  const guardarBorradorSugerencia = (
    quizId: string,
    preguntaId: string,
    texto: string,
    solicitudId: string | null,
  ) => {
    const clave = `${quizId}:${preguntaId}`;
    setBorradoresSugerencia((prev) => {
      if (!texto) {
        // Si trae id, es un envío confirmado: no borra lo que el alumno cambió después.
        if (!(clave in prev) || (solicitudId && prev[clave].solicitudId !== solicitudId)) return prev;
        const { [clave]: _omit, ...resto } = prev;
        return resto;
      }
      const previo = prev[clave];
      if (previo?.texto === texto && previo.solicitudId === solicitudId) return prev;
      return { ...prev, [clave]: { texto, solicitudId } };
    });
  };
  const bloqueo = useRef(false);
  const autorreloj = useRef<number | null>(null);
  const cargado = useRef(false);
  const versionRef = useRef(0);
  const guardadoRef = useRef("{}");
  const posicionGuardada = useRef(0);
  const reintento = useRef({ id: 0, fallos: 0 });
  // Envíos de la versión actual cuya respuesta se perdió: el servidor pudo guardar uno de ellos.
  const perdidos = useRef<Envio[]>([]);
  // Falló el último guardado, entrega o pausa: el aviso sigue hasta que uno se guarde.
  const rechazado = useRef(false);
  const montado = useRef(false);
  const tituloPregunta = useRef<HTMLHeadingElement>(null);
  const respuestasRef = useRef(respuestas);
  const vistaRef = useRef(vista);
  const colaRef = useRef(Promise.resolve());
  respuestasRef.current = respuestas;
  vistaRef.current = vista;
  const preguntas = vista?.secciones.flatMap((seccion) =>
    seccion.items.map((item) => ({ item, seccion: seccion.titulo }))) ?? [];
  const posicion = vista?.posicion ?? 0;
  const actual = preguntas[posicion];
  const restante = restanteQuiz(vista, ahora, desfase);
  const quizIdActual = vista?.id;
  const preguntaIdActual = vista?.finaliza && !vista.resultados && !vista.entregado ? actual?.item.id : undefined;
  const temaActual = preguntaIdActual ? actual?.item.tema : undefined;

  useEffect(() => {
    onContexto?.({
      ...(quizIdActual ? { quizId: quizIdActual } : {}),
      ...(preguntaIdActual ? { preguntaId: preguntaIdActual } : {}),
      ...(temaActual ? { tema: temaActual } : {}),
    });
  }, [onContexto, quizIdActual, preguntaIdActual, temaActual]);

  useEffect(() => () => { onContexto?.({}); }, [onContexto]);

  function encolar<T>(tarea: () => Promise<T>): Promise<T> {
    const corre = colaRef.current.then(tarea, tarea);
    colaRef.current = corre.then(() => undefined, () => undefined);
    return corre;
  }

  /** Hay respuestas que el servidor quizá no tiene, también si se perdió la respuesta de un envío distinto. */
  function hayPendiente() {
    const v = vistaRef.current;
    if (!v || v.resultados || v.entregado) return false;
    return [respuestasRef.current, ...perdidos.current.map((e) => e.respuestas)]
      .some((r) => JSON.stringify(r) !== guardadoRef.current);
  }

  function quitarReintento() {
    window.clearTimeout(reintento.current.id);
    reintento.current = { id: 0, fallos: 0 };
    setSinGuardar(false);
  }

  function programarReintento() {
    window.clearTimeout(reintento.current.id);
    // Al salir o al vencer el tiempo ya no se reintenta: la entrega lleva todo.
    if (!montado.current || autorreloj.current === vistaRef.current?.finaliza) return;
    const { fallos } = reintento.current;
    const id = window.setTimeout(() => {
      reintento.current.id = 0;
      void guardarBorrador();
    }, Math.min(ESPERA_REINTENTO_MS * 2 ** fallos, ESPERA_MAXIMA_MS));
    reintento.current = { id, fallos: fallos + 1 };
    setSinGuardar(true);
  }

  /** `conservar`: la pantalla tiene algo más nuevo que lo guardado, y se guardará al seguir. */
  function aplicarVista(nueva: VistaQuiz, conservar = false) {
    quitarReintento();
    perdidos.current = [];
    rechazado.current = false;
    versionRef.current = nueva.version;
    if (!conservar) {
      guardadoRef.current = JSON.stringify(nueva.respuestas);
      posicionGuardada.current = nueva.posicion;
      setRespuestas(nueva.respuestas);
    }
    const tomada = conservar && vistaRef.current ? { ...nueva, posicion: vistaRef.current.posicion } : nueva;
    setVista(tomada);
    vistaRef.current = tomada;
    setAhora(Date.now());
    setConfirmar(false);
    setAvisoSalida(false);
    setError("");
    // Con la computadora una hora atrasada, 15 minutos se mostraban como 75.
    setDesfase(desfaseServidor(nueva.servidor, Date.now()));
  }

  async function mandar(pedido: Record<string, unknown>, pedir: typeof fetch) {
    let respondido = false;
    try {
      let res = await pedir("/api/quiz", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(pedido),
      });
      // Sin sesión, el middleware manda el pedido a /login, que responde 200.
      if (res.status === 401 || (res.redirected && new URL(res.url).pathname === "/login")) {
        res = Response.json({ error: "Tu sesión venció. Vuelve a entrar." }, { status: 401 });
      }
      if (await faltaAviso(res)) {
        respondido = true;
        return null;
      }
      const data = await res.json().catch((e) => { if (res.ok) throw e; return {}; });
      // Un 5xx puede llegar después de que el servidor guardó.
      respondido = res.status < 500;
      return { res, data, pedido };
    } finally {
      if (!respondido && "respuestas" in pedido) perdidos.current.push(pedido as Envio);
    }
  }

  /** Tras un 409: si lo guardado es un envío nuestro cuya respuesta se perdió, toma esa versión. Si no, null. */
  async function recuperar(pedido: Envio): Promise<VistaQuiz | null> {
    const res = await fetch("/api/quiz", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ accion: "abrir", id: pedido.id }),
    });
    if (!res.ok) throw new Error("No pude abrir el quiz.");
    const nueva = await res.json() as VistaQuiz;
    const candidatos = [...perdidos.current, pedido];
    perdidos.current = [];
    const vistas = nueva.secciones.flatMap((s) => s.items);
    const limpias = (r: RespuestasQuiz) => JSON.stringify(limpiarRespuestas({ vistas } as EstadoQuiz, r));
    const guardado = limpias(nueva.respuestas);
    // Una versión más allá de la siguiente, o una pausa que no pedimos, es un cambio de otra pestaña.
    const propio = candidatos.find((e) => (nueva.entregado ? e.accion === "entregar"
      : nueva.version === e.version + 1 && (nueva.finaliza === null) === (e.accion === "pausar"))
      && e.posicion === nueva.posicion && limpias(e.respuestas) === guardado);
    if (!propio) return null;
    versionRef.current = nueva.version;
    guardadoRef.current = JSON.stringify(propio.respuestas);
    posicionGuardada.current = propio.posicion;
    return nueva;
  }

  /** Manda el pedido y, si hace falta, recupera una vez. null: no queda nada por hacer con la respuesta. */
  async function mandarQuiz(pedido: Record<string, unknown>, pedir: typeof fetch) {
    const primero = await mandar(pedido, pedir);
    if (primero?.res.status !== 409) return primero;
    if (pedido.accion === "reanudar") {
      // Si se perdió la respuesta de otro «Reanudar», el reloj ya corre en el servidor.
      const abierto = await mandar({ accion: "abrir", id: pedido.id }, pedir);
      if (!abierto?.res.ok) return abierto;
      const { entregado, finaliza, version } = abierto.data as VistaQuiz;
      return entregado || (finaliza !== null && version === versionRef.current + 1) ? abierto : primero;
    }
    if (!("respuestas" in pedido) || !perdidos.current.length) return primero;
    const nueva = await recuperar(pedido as Envio);
    if (!nueva) return primero;
    if (nueva.entregado || nueva.finaliza === null) {
      aplicarVista(nueva, !nueva.entregado);
      return null;
    }
    return mandar({
      ...pedido, respuestas: respuestasRef.current, posicion: vistaRef.current?.posicion ?? pedido.posicion, version: nueva.version,
    }, pedir);
  }

  // `cual` marca el botón que espera la respuesta: solo ese brilla.
  async function enviar(cuerpo: Record<string, unknown>, cual = String(cuerpo.accion)) {
    if (bloqueo.current) return;
    bloqueo.current = true;
    setOcupado(true);
    setBoton(cual);
    setArmando(cuerpo.accion === "armar");
    setError("");
    let limite = false;
    try {
      await encolar(async () => {
        const pedido = "version" in cuerpo ? { ...cuerpo, version: versionRef.current || cuerpo.version } : cuerpo;
        const respuesta = await mandarQuiz(pedido, (ruta, opciones) =>
          pedirConEspera(String(ruta), opciones as Parameters<typeof pedirConEspera>[1], setPuesto));
        if (!respuesta) return;
        const { res, data } = respuesta;
        if (!res.ok) {
          // «Ya usaste las 3 pausas» no lo resuelve un guardado: se quita al cambiar de pregunta.
          limite = res.status === 409;
          throw new Error(data.error ?? "No pude abrir el quiz.");
        }
        const nueva = data as VistaQuiz;
        // En pausa pudo quedar algo escrito sin guardar. «Reanudar» no manda versión: si saltó más de una, manda lo del servidor.
        aplicarVista(nueva, pedido.accion === "reanudar" && !nueva.entregado && nueva.version === versionRef.current + 1);
        if (pedido.accion === "armar" || pedido.accion === "abrir") setMinutos(nueva.tiempos[1]);
      });
    } catch (e) {
      rechazado.current = !limite;
      setError(e instanceof Error ? e.message : "No pude abrir el quiz.");
    } finally {
      bloqueo.current = false;
      setOcupado(false);
      setArmando(false);
      setBoton("");
    }
  }

  /** `ya`: lo pide el alumno al salir, así que no espera al reintento; en pausa no se puede guardar y se le dice cómo. */
  async function guardarBorrador(ya = false) {
    return encolar(async () => {
      const vigente = vistaRef.current;
      if (!vigente?.id || vigente.resultados || vigente.entregado) return true;
      if (vigente.finaliza === null) {
        if (!ya || !hayPendiente()) return true;
        setError("Pulsa «Reanudar» para guardar lo que escribiste.");
        return false;
      }
      const { posicion } = vigente;
      const payload = respuestasRef.current;
      const firma = JSON.stringify(payload);
      if (!versionRef.current) return true;
      if (firma === guardadoRef.current && posicion === posicionGuardada.current && !perdidos.current.length) {
        quitarReintento();
        return true;
      }
      if (!ya && (reintento.current.id || autorreloj.current === vigente.finaliza)) return false;
      try {
        const respuesta = await mandarQuiz({
          accion: "borrador", id: vigente.id, respuestas: payload, posicion, version: versionRef.current,
        }, fetch);
        // Se mostró la pausa o la entrega: solo está a salvo lo que llegó con ella.
        if (!respuesta) {
          return Boolean(vistaRef.current?.entregado) || JSON.stringify(respuestasRef.current) === guardadoRef.current;
        }
        const { res, data, pedido: enviado } = respuesta;
        // Repetir el mismo pedido no arregla un 4xx, salvo que el servidor esté lleno o lento.
        if (res.status >= 400 && res.status < 500 && res.status !== 408 && res.status !== 429) {
          quitarReintento();
          rechazado.current = true;
          setError(data.error ?? "No pude guardar el avance del quiz.");
          return false;
        }
        if (!res.ok) throw new Error("borrador");
        const nueva = data as VistaQuiz;
        // Se entregó en otra pantalla: se muestra, como con cualquier otra acción.
        if (nueva.entregado) {
          aplicarVista(nueva);
          return true;
        }
        // Solo se toma la versión: la posición y las respuestas de la pantalla pueden ser más nuevas.
        quitarReintento();
        if (rechazado.current) setError("");
        rechazado.current = false;
        perdidos.current = [];
        versionRef.current = nueva.version;
        guardadoRef.current = JSON.stringify(enviado.respuestas);
        posicionGuardada.current = Number(enviado.posicion);
        setVista((prev) => prev && { ...prev, version: nueva.version });
        return true;
      } catch {
        programarReintento();
        return false;
      }
    });
  }

  function mover(paso: 1 | -1) {
    const previa = vistaRef.current;
    if (!previa) return;
    const destino = previa.posicion + paso;
    if (destino < 0 || destino >= preguntas.length) return;
    vistaRef.current = { ...previa, posicion: destino };
    setVista((prev) => prev && { ...prev, posicion: destino });
    if (!rechazado.current) setError("");
    setAvisoSalida(false);
    void guardarBorrador();
  }

  // En la primera y la última pregunta, el botón recién pulsado se desactiva y soltaría el foco.
  useEffect(() => {
    const enfocado = document.activeElement;
    if (enfocado instanceof HTMLButtonElement && enfocado.disabled) tituloPregunta.current?.focus({ preventScroll: true });
  }, [posicion]);

  function cargarHistorial() {
    setErrorHistorial(false);
    fetch("/api/quiz", { cache: "no-store" }).then(async (res) => {
      if (!res.ok) throw Error("historial");
      const data = await res.json();
      setHistorial(data.intentos);
      setProxima(data.proxima ?? null);
    }).catch(() => setErrorHistorial(true));
  }

  function otroQuiz() {
    setVista(null);
    setRespuestas({});
    setBorradoresSugerencia({});
    setError("");
    setConfirmar(false);
    cargarHistorial();
  }

  useEffect(() => {
    if (cargado.current) return;
    cargado.current = true;
    if (idInicial) void enviar({ accion: "abrir", id: idInicial });
    cargarHistorial();
    // Solo al montar: el chat crea un quiz nuevo con otra clave.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idInicial]);

  useEffect(() => {
    if (!vista?.finaliza) return;
    const id = window.setInterval(() => setAhora(Date.now()), 500);
    return () => window.clearInterval(id);
  }, [vista?.finaliza]);

  useEffect(() => {
    if (!vista?.finaliza || restante > 0 || ocupado || autorreloj.current === vista.finaliza) return;
    autorreloj.current = vista.finaliza;
    quitarReintento();
    void enviar({ accion: "entregar", id: vista.id, respuestas, posicion: vista.posicion, version: vista.version });
    // enviar lee la versión vigente desde un ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vista, restante, ocupado, respuestas]);

  useEffect(() => {
    if (!vista?.finaliza || vista.resultados || vista.entregado) return;
    // Si no hay nada que enviar lo decide guardarBorrador en su turno: un guardado en curso puede cambiar lo guardado.
    const id = window.setTimeout(() => { void guardarBorrador(); }, 400);
    return () => window.clearTimeout(id);
    // guardarBorrador lee refs; recrearla no debe reprogramar el guardado.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [respuestas, vista?.id, vista?.finaliza, vista?.entregado, vista?.resultados]);

  useEffect(() => {
    montado.current = true;
    const avisar = (evento: BeforeUnloadEvent) => {
      if (!hayPendiente()) return;
      evento.preventDefault();
    };
    const flush = () => {
      const v = vistaRef.current;
      if (!v?.id || v.finaliza === null || v.resultados || v.entregado || !versionRef.current
        || (!hayPendiente() && v.posicion === posicionGuardada.current)) return;
      void fetch("/api/quiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          accion: "borrador", id: v.id, respuestas: respuestasRef.current, posicion: v.posicion, version: versionRef.current,
        }),
        keepalive: true,
      });
    };
    window.addEventListener("beforeunload", avisar);
    window.addEventListener("pagehide", flush);
    return () => {
      montado.current = false;
      window.clearTimeout(reintento.current.id);
      window.removeEventListener("beforeunload", avisar);
      window.removeEventListener("pagehide", flush);
    };
  }, []);

  const responder = (accion: Accion) => {
    if (vista) void enviar({ accion, id: vista.id, respuestas, posicion, version: vista.version });
  };
  const intentarSalir = () => {
    if (hayPendiente()) setAvisoSalida(true);
    else onSalir();
  };
  useImperativeHandle(guardarAlCerrar, () => () => {
    if (vista?.finaliza && (hayPendiente() || posicion !== posicionGuardada.current)) responder("guardar");
  });
  const espera = (cual: string) => ocupado && boton === cual;
  const reloj = [Math.floor(restante / 60_000), Math.floor(restante / 1000) % 60]
    .map((n) => n.toString().padStart(2, "0")).join(":");

  return <section className="practica quiz" aria-labelledby="quiz-titulo">
      <header className="practica-cab">
        <div><p className="practica-kicker">EDÜKA</p>
          <h2 id="quiz-titulo" tabIndex={-1}>{vista?.titulo ?? "Quiz práctico"}</h2></div>
        <button type="button" className="practica-btn" onClick={intentarSalir}>Volver al chat</button>
      </header>
      {avisoSalida && <div className="practica-msg info" role="status">
        <p>Hay respuestas sin guardar. Si sales, se guarda el borrador antes de volver al chat.</p>
        <div className="practica-acciones">
          <button type="button" className="practica-btn principal" disabled={ocupado}
            onClick={() => { void guardarBorrador(true).then((ok) => { if (ok) intentarSalir(); }); }}>Guardar y salir</button>
          <button type="button" className="practica-btn" disabled={ocupado} onClick={() => setAvisoSalida(false)}>Seguir en el quiz</button>
        </div>
      </div>}
      {error && <p className="practica-msg aviso" role="alert">{error}</p>}
      {sinGuardar && <p className="practica-msg aviso" role="alert">No se guardó tu última respuesta. Se volverá a intentar.</p>}
      {puesto !== null && <p className="practica-msg info" role="status">{textoEspera(puesto)}</p>}
      {!vista ? <>
        <form className="practica-tarjeta" onSubmit={(evento) => {
          evento.preventDefault();
          void enviar({ accion: "armar", modo, temas, pedido });
        }}>
          <h2>¿Qué quieres practicar?</h2>
          <div className="quiz-modos">
            {[{ modo: "temas" as const, nombre: "Por tema" }, ...simulacros(proxima)].map((opcion) => <label key={opcion.modo} className="quiz-modo">
              <input type="radio" name="modo" checked={modo === opcion.modo} onChange={() => setModo(opcion.modo)} disabled={ocupado} />
              <span>{opcion.nombre}{opcion.modo === proxima && <strong> · Próxima</strong>}</span>
            </label>)}
          </div>
          {modo !== "temas" && <p className="practica-sub">Trae preguntas de lo que entra en esa evaluación, sobre 20 puntos.
            Si falta algún tema o hay menos puntos, te lo diremos antes de empezar. Por ahora no incluye redacción ni análisis sintáctico: en este simulacro, esos puntos se reparten entre las demás preguntas.</p>}
          {modo === "temas" && <fieldset className="quiz-temas">
            <legend>{pedido ? "Elige los temas o usa tu pedido del chat." : "Elige uno o más temas."}</legend>
            {TEMAS.filter((tema) => tema.id !== "lecturas").map((tema) => <label key={tema.id}>
              <input type="checkbox" checked={temas.includes(tema.id)} disabled={ocupado} onChange={(e) =>
                setTemas((prev) => e.target.checked ? [...prev, tema.id] : prev.filter((id) => id !== tema.id))} />
              {tema.nombre}
            </label>)}
          </fieldset>}
          {modo === "temas" && temas.length > 8 && <p className="practica-sub">Se elegirán ocho de los temas marcados para este intento.</p>}
          <div className="practica-acciones"><button className="practica-btn principal" aria-busy={espera("armar")}
            disabled={ocupado || (modo === "temas" && !temas.length && !pedido)}>
            {ocupado ? "Preparando ejercicios…" : "Preparar quiz"}
          </button></div>
          {armando && puesto === null && <PreparandoQuiz />}
        </form>
        {!!historial.length && <article className="practica-tarjeta"><h2>Mis quizzes</h2>
          {historial.map((intento) => <button className="quiz-intento" key={intento.id} disabled={ocupado}
            aria-busy={espera(`abrir:${intento.id}`)}
            onClick={() => void enviar({ accion: "abrir", id: intento.id }, `abrir:${intento.id}`)}>
            {intento.titulo} <span>{intento.terminado ? "Ver resultado" : "Continuar"}</span>
          </button>)}
        </article>}
        {errorHistorial && <p className="practica-sub">No se pudo cargar el historial.</p>}
      </> : vista.resultados ? <Resultados vista={vista} onOtro={otroQuiz} ocupado={ocupado}
        onReintentar={() => responder("entregar")}
        borradorDe={(preguntaId) => borradorSugerenciaDe(vista.id, preguntaId)}
        onBorrador={(preguntaId, texto, solicitudId) => guardarBorradorSugerencia(vista.id, preguntaId, texto, solicitudId)} /> : vista.entregado ? (
        <article className="practica-tarjeta"><h2>Quiz entregado</h2>
          <p>Tus respuestas están guardadas. Puedes volver a pedir la corrección.</p>
          <div className="practica-acciones"><button className="practica-btn principal" disabled={ocupado}
            aria-busy={espera("entregar")} onClick={() => responder("entregar")}>{ocupado ? "Corrigiendo…" : "Ver corrección"}</button></div>
        </article>
      ) : vista.restante === null ? (
        <article className="practica-tarjeta">
          <h2>Elige el tiempo</h2>
          <p>{preguntas.length} preguntas. Verás el puntaje y la corrección al entregar.</p>
          {vista.aviso && <p className="practica-msg info">{vista.aviso}</p>}
          <div className="practica-acciones">{vista.tiempos.map((m) => <label key={m} className="quiz-modo">
            <input type="radio" name="minutos" checked={minutos === m} onChange={() => setMinutos(m)} disabled={ocupado} />
            {m} min
          </label>)}</div>
          <div className="practica-acciones"><button className="practica-btn principal" disabled={ocupado}
            aria-busy={espera("reloj")} onClick={() => void enviar({ accion: "reloj", id: vista.id, minutos })}>Empezar</button></div>
        </article>
      ) : vista.finaliza === null ? (
        <article className="practica-tarjeta"><h2>Quiz en pausa</h2><p>Tiempo restante {reloj}</p>
          <div className="practica-acciones"><button className="practica-btn principal" disabled={ocupado}
            aria-busy={espera("reanudar")} onClick={() => void enviar({ accion: "reanudar", id: vista.id })}>Reanudar</button></div>
        </article>
      ) : actual && (
        <article className="practica-tarjeta">
          <div className="quiz-progreso">
            <div><p className="practica-fase">{actual.seccion}</p><p>Pregunta {posicion + 1} de {preguntas.length}</p></div>
            <span className="quiz-reloj" role="timer" aria-label={`Tiempo restante ${reloj}`}>{reloj}</span>
          </div>
          <h2 ref={tituloPregunta} tabIndex={-1}>{actual.item.enunciado}</h2>
          <RespuestaQuiz key={`respuesta-${actual.item.id}`} item={actual.item} valores={respuestas[actual.item.id] ?? {}} ocupado={ocupado || restante <= 0}
            elegir={(id, valor) => setRespuestas((prev) => ({ ...prev,
              [actual.item.id]: { ...prev[actual.item.id], [id]: valor },
            }))} />
          {actual.item.formato === "redaccion" && <FotoManuscrita key={actual.item.id}
            tema={actual.item.tema} desactivado={ocupado || restante <= 0}
            usarTexto={(texto) => setRespuestas((prev) => ({ ...prev, [actual.item.id]: { respuesta: texto } }))} />}
          {confirmar && <div className="practica-msg info" role="status">
            <p>Al entregar se cerrará el quiz. Puedes volver a tus respuestas antes de confirmar.</p>
            <div className="practica-acciones">
              <button className="practica-btn principal" disabled={ocupado} aria-busy={espera("entregar")}
                onClick={() => responder("entregar")}>Confirmar entrega</button>
              <button className="practica-btn" disabled={ocupado} onClick={() => setConfirmar(false)}>Seguir respondiendo</button>
            </div>
          </div>}
          {!confirmar && <div className="practica-acciones">
            <button className="practica-btn" disabled={ocupado || !posicion || restante <= 0}
              onClick={() => mover(-1)}>Anterior</button>
            <button className="practica-btn principal" disabled={ocupado || posicion === preguntas.length - 1 || restante <= 0}
              onClick={() => mover(1)}>Siguiente</button>
            <button className="practica-btn" disabled={ocupado || restante <= 0} aria-busy={espera("pausar")}
              onClick={() => responder("pausar")}>Pausar</button>
            <button className="practica-btn" disabled={ocupado} aria-busy={espera("entregar")}
              onClick={() => restante <= 0 ? responder("entregar") : setConfirmar(true)}>
              {ocupado && restante <= 0 ? "Corrigiendo…" : "Entregar"}
            </button>
          </div>}
          <SugerenciaPregunta
            key={actual.item.id}
            quizId={vista.id}
            item={actual.item}
            borrador={borradorSugerenciaDe(vista.id, actual.item.id)}
            onBorrador={(texto, solicitudId) => guardarBorradorSugerencia(vista.id, actual.item.id, texto, solicitudId)}
          />
        </article>
      )}
  </section>;
}

function Resultados({ vista, onOtro, onReintentar, ocupado, borradorDe, onBorrador }: {
  vista: VistaQuiz;
  onOtro: () => void;
  onReintentar: () => void;
  ocupado: boolean;
  borradorDe: (preguntaId: string) => BorradorSugerencia;
  onBorrador: (preguntaId: string, texto: string, solicitudId: string | null) => void;
}) {
  const resultados = vista.resultados ?? [];
  const cuenta = resultados.filter((r) => r.pendiente !== "redaccion");
  const hayPendiente = resultados.some((r) => r.pendiente);
  const items = new Map(vista.secciones.flatMap((s) => s.items).map((i) => [i.id, i]));
  return <>
    <article className="practica-tarjeta"><h2>Resultado</h2>
      <p className="quiz-puntaje">{numero.format(cuenta.reduce((n, r) => n + r.puntos, 0))}
        {" / "}{numero.format(cuenta.reduce((n, r) => n + r.maximo, 0))} puntos</p>
      {hayPendiente && <p>Parte de la corrección no está lista. Lo ya calificado se conserva.</p>}
      {hayPendiente && <button type="button" className="practica-btn principal" disabled={ocupado}
        onClick={onReintentar}>{ocupado ? "Corrigiendo…" : "Reintentar la corrección"}</button>}
      <button type="button" className="practica-btn quiz-nuevo" onClick={onOtro}>Preparar otro quiz</button>
    </article>
    {resultados.map((resultado) => {
      const item = items.get(resultado.id)!;
      const etiqueta = (id: string) => item.campos.find((c) => c.id === id)?.etiqueta ?? id;
      const respuesta = (id: string, valor: string) =>
        !valor ? "" : (id === "limite" || id === "limite2" || item.campos.find((c) => c.id === id)?.opciones.length)
          ? etiquetaOpcion(item, valor) : valor;
      const cabecera = <>
        <p className="practica-fase">{temaPorId(resultado.tema)?.nombre} · {numero.format(resultado.puntos)} / {numero.format(resultado.maximo)}</p>
        <h2>{item.enunciado}</h2>
        <ImagenQuiz item={item} />
        {item.texto && <p className="practica-cita quiz-texto">{item.texto}</p>}
        {resultado.pendiente === "redaccion" && <p>Esta redacción todavía no tiene corrección.</p>}
        {resultado.pendiente === "alternativas" && <p>Esta nota es la corrección por clave. La revisión de otras respuestas quedó pendiente.</p>}
      </>;
      if (item.formato === "marcar") {
        const clave = new Set(Object.keys(resultado.clave ?? {}));
        const sobran = resultado.mal.filter((id) => !clave.has(id));
        const faltan = resultado.mal.filter((id) => clave.has(id));
        const lista = (ids: string[]) => ids.map(etiqueta).join(", ");
        return <article className="practica-tarjeta" key={resultado.id}>
          {cabecera}
          {faltan.length > 0 && <p>Faltó marcar: {lista(faltan)}</p>}
          {sobran.length > 0 && <p>Marcaste de más: {lista(sobran)}</p>}
          <div><h3>Respuesta correcta</h3><p>{lista([...clave])}</p></div>
          {resultado.explicacion && <p className="quiz-texto">{resultado.explicacion}</p>}
          <SugerenciaPregunta
            quizId={vista.id}
            item={item}
            borrador={borradorDe(item.id)}
            onBorrador={(texto, solicitudId) => onBorrador(item.id, texto, solicitudId)}
          />
        </article>;
      }
      return <article className="practica-tarjeta" key={resultado.id}>
        {cabecera}
        {item.formato === "sintaxis" && resultado.grupos
          ? <ResultadoGrupos item={item} respuesta={vista.respuestas[item.id]} resultado={resultado} />
          : <>
          {resultado.mal.length > 0 && <ul>{resultado.mal.map((id) => <li key={id}>
            {etiqueta(id)} · {respuesta(id, vista.respuestas[item.id]?.[id] ?? "") || "Sin respuesta"}
          </li>)}</ul>}
          {resultado.faltas.length > 0 && <ul>{resultado.faltas.map((falta, i) => <li key={i}>
            {falta.escrita} → {falta.correcta}
          </li>)}</ul>}
          {resultado.clave && <div><h3>Respuesta correcta</h3><ul>
            {Object.entries(resultado.clave).map(([id, valor]) => <li key={id}>{etiqueta(id)} · {respuesta(id, valor)}</li>)}
          </ul></div>}
        </>}
        {resultado.explicacion && <p className="quiz-texto">{resultado.explicacion}</p>}
        <SugerenciaPregunta
          quizId={vista.id}
          item={item}
          borrador={borradorDe(item.id)}
          onBorrador={(texto, solicitudId) => onBorrador(item.id, texto, solicitudId)}
        />
      </article>;
    })}
  </>;
}
