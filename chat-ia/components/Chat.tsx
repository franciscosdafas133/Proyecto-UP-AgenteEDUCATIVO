"use client";

import { useCallback, useEffect, useRef, useState, type MouseEvent as Clic } from "react";
import { useRouter } from "next/navigation";
import { uid, type AdjuntoMensaje, type Conversation, type Message } from "@/lib/types";
import { faltaAviso } from "@/lib/aviso-cliente";
import { ERRORES, MAX_MENSAJE, errorDeRespuesta, largoMensaje, textoContador, tramoContador } from "@/lib/errores-chat";
import { hoy } from "@/lib/calendario";
import { alCambiarConversacion } from "@/lib/cierre-vista";
import { aplicarEventoHistorial, cargarHistorial, claveHistorial, guardarConversacion, leerConversaciones } from "@/lib/conversaciones";
import { fusionarHistorial } from "@/lib/historial-servidor";
import { NDJSON_CHAT, leerRespuestaChat, puedeValorarRespuesta } from "@/lib/flujo-chat";
import { CONSULTA_ADJUNTO_DEFECTO, prepararAdjunto, type AdjuntoPayload } from "@/lib/preparar-adjunto";
import { trasReemplazo } from "@/lib/reemplazo";
import { pedirConEspera, textoEspera } from "@/lib/semaforo-cliente";
import { enlaceQuiz, PALABRA_QUIZ, pideQuiz, type AperturaQuiz } from "@/lib/quiz-practico";
import { quizRecordado, recordarQuiz } from "@/lib/quiz-en-curso";
import { temaDeTexto, temaPorId, SIN_TEMA, type Tema } from "@/lib/temas";
import { pidePracticaGuiada } from "@/lib/intencion";
import type { Inicio as DatosInicio } from "@/lib/inicio";
import FormSalir from "./FormSalir";
import Sidebar from "./Sidebar";
import Composer from "./Composer";
import Inicio from "./Inicio";
import MessageBubble, { type EstadoValoracion } from "./MessageBubble";
import Practica, { SelectorTema } from "./Practica";
import QuizPractico from "./QuizPractico";
import { BotonSugerencia } from "./Sugerencia";
import type { ContextoSugerencia } from "@/lib/sugerencias";
import { AvatarEduka, NombreEduka } from "./Marca";
import { MenuIcon, MoonIcon, SunIcon } from "./icons";
import "./pluma.css";

const SIN_MENSAJES: Message[] = [];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const PLAZO_HISTORIAL_MS = 5000;
const INACTIVIDAD_DIA_MS = 4 * 60 * 60 * 1000;
// Lo más que tarda en empezar una respuesta: 60 s de cola y 100 s del motor, con holgura.
const ESPERA_RESPUESTA_MS = 3 * 60 * 1000;

function idEstable(actual?: string): string {
  return actual && UUID.test(actual) ? actual : crypto.randomUUID();
}

function sigueActiva(conv: Conversation, fechaHoy = hoy(), ahora = Date.now()): boolean {
  return hoy(new Date(conv.updatedAt)) >= fechaHoy || ahora - conv.updatedAt < INACTIVIDAD_DIA_MS;
}

function activaDeHoy(lista: Conversation[], fechaHoy = hoy(), ahora = Date.now()): string | null {
  const ultima = [...lista]
    .filter((c) => c.messages.length > 0 && Number.isFinite(c.updatedAt))
    .sort((a, b) => b.updatedAt - a.updatedAt)[0];
  return ultima && sigueActiva(ultima, fechaHoy, ahora) ? ultima.id : null;
}

const REVISAR_QUIZ_MS = 60_000;

// «Practiquemos el sujeto paso a paso» abre la práctica guiada; «Explícame paso a paso…» va al tutor.
function pidePasoAPaso(texto: string): Tema | undefined {
  return pidePracticaGuiada(texto) ? temaDeTexto(texto) : undefined;
}

export default function Chat({ usuarioId, inicio }: { usuarioId: string; inicio?: DatosInicio }) {
  const router = useRouter();
  const routerRef = useRef(router);
  routerRef.current = router;
  const [practica, setPractica] = useState<Tema | "elegir" | null>(null);
  // El quiz se abre dentro del panel del chat; la clave fuerza un quiz nuevo en cada apertura.
  const [quiz, setQuiz] = useState<(AperturaQuiz & { clave: number; recordado?: boolean }) | null>(null);
  const [contextoQuiz, setContextoQuiz] = useState<{ quizId?: string; preguntaId?: string; tema?: string }>({});
  const [quizPendiente, setQuizPendiente] = useState<string | null>(null);
  const recordar = useCallback((id: string | null) => recordarQuiz(usuarioId, id), [usuarioId]);
  const [contextoPractica, setContextoPractica] = useState<{ practicaId?: string }>({});
  const [preparandoAdjunto, setPreparandoAdjunto] = useState(false);
  const [focoAdjuntar, setFocoAdjuntar] = useState(0);
  // Adjuntos procesados en sesión (por solicitudId) para reintentar/regenerar sin guardar base64 en localStorage.
  const adjuntosRef = useRef<Map<string, AdjuntoPayload>>(new Map());
  const previewUrlsRef = useRef<string[]>([]);
  // Generación de vista/conversación: si el usuario cambia antes de terminar prepararAdjunto, se cancela el envío.
  const contextoEnvioRef = useRef(0);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const historialRef = useRef<Conversation[]>([]);
  const guardarQuiz = useRef<(() => void) | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeIdRef = useRef<string | null>(null);
  activeIdRef.current = activeId;
  const [anuncio, setAnuncio] = useState("");
  const anuncioRef = useRef("");
  const anuncioTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [estadosValoracion, setEstadosValoracion] = useState<Record<string, EstadoValoracion>>({});
  const valorandoRef = useRef<Set<string>>(new Set());
  const valoradosLocalRef = useRef<Set<string>>(new Set());
  const guardadosSesionRef = useRef<Set<string>>(new Set());
  const montadoRef = useRef(true);
  const timersValoracionRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());
  const [streamingId, setStreamingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Puesto en la cola cuando el servidor está lleno (null: no espera).
  const [puesto, setPuesto] = useState<number | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [historialListo, setHistorialListo] = useState(false);
  // Si el alumno ya escribió, preguntó o eligió vista antes de que llegue /api/historial, no se cambia su conversación.
  const usuarioInteractuoRef = useRef(false);
  const sesionesEnviadasRef = useRef<Set<string>>(new Set());
  const marcarActividad = useCallback(() => { usuarioInteractuoRef.current = true; }, []);
  const borradorPendienteRef = useRef(false);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);
  const desplazarAlFinal = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, []);
  const vista = quiz ?? practica;
  const vistaAnterior = useRef(vista);
  const tituloVista = quiz ? "quiz-titulo" : practica === "elegir" ? "practica-elegir" : practica ? "practica-pregunta" : "chat-title";

  useEffect(() => {
    if (vistaAnterior.current === vista) return;
    vistaAnterior.current = vista;
    document.getElementById(tituloVista)?.focus({ preventScroll: true });
  }, [vista, tituloVista]);

  const storageKey = claveHistorial(usuarioId);

  const mostrarHistorial = useCallback((lista: Conversation[]) => {
    historialRef.current = lista;
    setConversations(lista);
  }, []);

  const active = conversations.find((c) => c.id === activeId) ?? null;
  const messages = active?.messages ?? SIN_MENSAJES;

  const diaInicialRef = useRef<string | null>(null);
  if (diaInicialRef.current === null) diaInicialRef.current = hoy();
  const fechaInicioRef = useRef(inicio?.fecha ?? diaInicialRef.current);
  fechaInicioRef.current = inicio?.fecha ?? diaInicialRef.current;
  const vistaRef = useRef(vista);
  vistaRef.current = vista;
  const ocupado = streamingId !== null || preparandoAdjunto;
  const ocupadoRef = useRef(false);
  ocupadoRef.current = ocupado;
  const activeRef = useRef<Conversation | null>(null);
  activeRef.current = active;

  /* Al volver a la pestaña otro día en Lima (o al reaparecer el inicio), muestra el inicio y refresca solo si no hay
     nada abierto ni sin enviar: si router.refresh() falla, Next recarga la página entera y borraría borradores. */
  const comprobarDia = useCallback(() => {
    if (document.visibilityState !== "visible") return;
    const actual = hoy();
    if (actual <= fechaInicioRef.current) return;
    if (vistaRef.current || borradorPendienteRef.current || ocupadoRef.current) return;
    const activa = activeRef.current;
    let enInicio = !activa || activa.messages.length === 0;
    if (!enInicio && activa && Number.isFinite(activa.updatedAt) && !sigueActiva(activa, actual)) {
      for (const timer of timersValoracionRef.current.values()) clearTimeout(timer);
      timersValoracionRef.current.clear();
      setEstadosValoracion((prev) => {
        const enVuelo = Object.entries(prev).filter(([, estado]) => estado.tipo === "guardando");
        return enVuelo.length ? Object.fromEntries(enVuelo) : {};
      });
      estabaEnInicioRef.current = true;
      setActiveId(null);
      setError(null);
      stickToBottom.current = true;
      enInicio = true;
    }
    if (enInicio && navigator.onLine !== false) routerRef.current.refresh();
  }, []);

  useEffect(() => {
    document.addEventListener("visibilitychange", comprobarDia);
    window.addEventListener("pageshow", comprobarDia);
    return () => {
      document.removeEventListener("visibilitychange", comprobarDia);
      window.removeEventListener("pageshow", comprobarDia);
    };
  }, [comprobarDia]);

  const enInicio = !vista && messages.length === 0;
  const estabaEnInicioRef = useRef(enInicio);
  const estabaOcupadoRef = useRef(ocupado);
  useEffect(() => {
    const volvio = enInicio && !estabaEnInicioRef.current;
    const seLibero = enInicio && estabaOcupadoRef.current && !ocupado;
    estabaEnInicioRef.current = enInicio;
    estabaOcupadoRef.current = ocupado;
    if (volvio || seLibero) comprobarDia();
  }, [enInicio, ocupado, comprobarDia]);

  /* El chat avisa si quedó un quiz empezado. Lo dice el servidor: vale también desde otro equipo.
     Mientras se ve, se vuelve a consultar: puede vencer o entregarse en otra pantalla. */
  // Con una conversación abierta se pregunta después del historial, que va primero.
  const enChat = enInicio || (!vista && historialListo);
  useEffect(() => {
    if (!loaded) return;
    if (!enChat) {
      setQuizPendiente(null);
      return;
    }
    let vigente = true;
    let seguir = true;
    const consultar = () => fetch("/api/quiz", { cache: "no-store" }).then(async (res) => {
      const { intentos } = await res.json() as {
        intentos?: { id: string; terminado: boolean; entregado?: boolean; sinEmpezar?: boolean }[];
      };
      if (!vigente || !intentos) return;
      const abierto = intentos.find((i) => !i.terminado && !i.entregado && !i.sinEmpezar);
      seguir = Boolean(abierto);
      setQuizPendiente(abierto?.id ?? null);
    }).catch(() => {});
    void consultar();
    const reloj = setInterval(() => {
      if (seguir && document.visibilityState === "visible") void consultar();
    }, REVISAR_QUIZ_MS);
    return () => {
      vigente = false;
      clearInterval(reloj);
    };
  }, [loaded, enChat, enInicio]);

  // Si el alumno cierra el quiz o pasa a otra vista, al recargar ya no se abre solo.
  const quizAnterior = useRef(quiz);
  useEffect(() => {
    if (quizAnterior.current && quizAnterior.current !== quiz) recordar(null);
    quizAnterior.current = quiz;
  }, [quiz, recordar]);

  /* Cada cuenta ve solo sus conversaciones. El historial viejo del navegador no se mezcla. */
  useEffect(() => {
    usuarioInteractuoRef.current = false;
    setHistorialListo(false);
    let lista: Conversation[] = [];
    try {
      lista = cargarHistorial(localStorage, storageKey);
    } catch {}
    mostrarHistorial(lista);
    setActiveId(activaDeHoy(lista));
    const sincronizar = (evento: StorageEvent) => {
      if (evento.storageArea !== localStorage) return;
      const cambio = aplicarEventoHistorial(historialRef.current, storageKey, {
        key: evento.key,
        storage: localStorage,
      });
      if (cambio.lista === historialRef.current) return;
      mostrarHistorial(cambio.lista);
      if (evento.key === null) setActiveId(null);
      else if (cambio.quitarActiva) setActiveId((actual) => (actual === cambio.quitarActiva ? null : actual));
    };
    window.addEventListener("storage", sincronizar);
    setDark(document.documentElement.classList.contains("dark"));
    setLoaded(true);

    /* El servidor guarda cada conversación: al volver a entrar o desde otro equipo se recupera. */
    let vigente = true;
    const control = new AbortController();
    const plazo = setTimeout(() => {
      if (vigente) setHistorialListo(true);
    }, PLAZO_HISTORIAL_MS);
    void (async () => {
      try {
        const res = await fetch("/api/historial", { cache: "no-store", signal: control.signal });
        const cuerpo: { conversaciones?: unknown } | null = res.ok ? await res.json() : null;
        if (!vigente || control.signal.aborted || !cuerpo || !Array.isArray(cuerpo.conversaciones)) return;
        const remotas = leerConversaciones(JSON.stringify(cuerpo.conversaciones))
          .filter((c) => !c.sesionId || !sesionesEnviadasRef.current.has(c.sesionId));
        // Lo enviado o regenerado en esta pestaña no se reemplaza con un historial que llega después.
        const { lista: unida, cambiadas } = fusionarHistorial(historialRef.current, remotas, valoradosLocalRef.current);
        if (!cambiadas.length) return;
        for (const fila of cambiadas) {
          try { guardarConversacion(localStorage, storageKey, fila); } catch {}
        }
        mostrarHistorial(unida);
        if (!usuarioInteractuoRef.current) {
          const deHoy = activaDeHoy(unida);
          if (deHoy) setActiveId((actual) => actual ?? deHoy);
        }
      } catch {
      } finally {
        clearTimeout(plazo);
        if (vigente) setHistorialListo(true);
      }
    })();
    return () => {
      vigente = false;
      clearTimeout(plazo);
      control.abort();
      window.removeEventListener("storage", sincronizar);
    };
  }, [mostrarHistorial, storageKey]);

  // El aviso sobre la conversación achica el área de mensajes: si estaba abajo, sigue abajo.
  const avisoSobreMensajes = !enInicio && quizPendiente !== null;
  /* ---------- Autoscroll (solo si el usuario está abajo) ---------- */
  useEffect(() => {
    const el = scrollRef.current;
    if (vista || !el) return;
    // El inicio se lee desde arriba: al final quedarían a la vista solo las sugerencias.
    if (!messages.length) el.scrollTop = 0;
    else if (stickToBottom.current) desplazarAlFinal();
  }, [messages, vista, streamingId, error, avisoSobreMensajes, desplazarAlFinal]);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  /* ---------- Helpers de estado ---------- */
  const guardar = useCallback((fila: Conversation) => {
    try { guardarConversacion(localStorage, storageKey, fila); } catch {}
    mostrarHistorial([fila, ...historialRef.current.filter((c) => c.id !== fila.id)]);
  }, [mostrarHistorial, storageKey]);

  const updateConv = useCallback((id: string, fn: (c: Conversation) => Conversation) => {
    const actual = historialRef.current.find((c) => c.id === id);
    if (actual) guardar(fn(actual));
  }, [guardar]);

  const appendToMessage = (convId: string, msgId: string, chunk: string) =>
    updateConv(convId, (c) => ({
      ...c,
      updatedAt: Date.now(),
      messages: c.messages.map((m) => (m.id === msgId ? { ...m, content: trasReemplazo(m.content + chunk) } : m)),
    }));

  const marcarIncompleta = (convId: string, assistantId: string) => {
    updateConv(convId, (c) => ({
      ...c,
      messages: c.messages.flatMap((m) => {
        if (m.id !== assistantId) return [m];
        if (!m.content) return [];
        return [{ ...m, interrumpido: true }];
      }),
    }));
  };

  /* ---------- Llamada al backend con streaming ---------- */
  const streamReply = async (
    convId: string,
    history: Message[],
    sesionId?: string,
    regenerar = false,
    adjunto?: AdjuntoPayload,
  ) => {
    const base = history.map((m) => ({ ...m }));
    const pregunta = [...base].reverse().find((m) => m.role === "user" && m.interrumpido !== true);
    if (pregunta && !pregunta.solicitudId) pregunta.solicitudId = crypto.randomUUID();
    const adjuntoAEnviar = adjunto ?? (pregunta?.solicitudId ? adjuntosRef.current.get(pregunta.solicitudId) : undefined);
    const sesion = idEstable(sesionId);
    sesionesEnviadasRef.current.add(sesion);
    const assistant: Message = { id: uid(), role: "assistant", content: "", createdAt: Date.now() };
    updateConv(convId, (c) => ({
      ...c,
      sesionId: sesion,
      messages: [...base, assistant],
      updatedAt: Date.now(),
    }));
    setStreamingId(assistant.id);
    setError(null);
    setAnuncio("");
    stickToBottom.current = true;

    const controller = new AbortController();
    abortRef.current = controller;
    const fallar = (texto: string) => {
      marcarIncompleta(convId, assistant.id);
      // Si el alumno ya pasó a otra conversación, el aviso no es de la que está viendo.
      if (activeIdRef.current === convId) setError(texto);
    };
    // Al recargar o cerrar, esta pestaña deja de esperar: la pregunta queda lista para reintentar.
    // Si el navegador guarda la página en memoria (persisted), la respuesta todavía puede llegar.
    const alSalir = (e: PageTransitionEvent) => { if (!e.persisted) marcarIncompleta(convId, assistant.id); };
    window.addEventListener("pagehide", alSalir);
    let recibida = false;

    try {
      const res = await pedirConEspera("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: NDJSON_CHAT },
        signal: controller.signal,
        body: JSON.stringify({
          messages: [{ role: "user", content: pregunta?.content ?? "" }],
          sesionId: sesion,
          regenerar,
          turnoId: pregunta?.turnoId,
          solicitudId: pregunta?.solicitudId,
          ...(adjuntoAEnviar ? { adjunto: adjuntoAEnviar } : {}),
        }),
      }, setPuesto);
      recibida = true;
      if (await faltaAviso(res)) return fallar(ERRORES.general);
      const fallo = await errorDeRespuesta(res);
      if (fallo || !res.body) return fallar(fallo ?? ERRORES.general);
      const nuevaSesion = res.headers.get("x-sesion-id");
      const turnoId = res.headers.get("x-turno-id");
      if (nuevaSesion || turnoId) {
        updateConv(convId, (c) => ({
          ...c,
          sesionId: nuevaSesion ?? c.sesionId,
          messages: c.messages.map((m) => (turnoId && pregunta && m.id === pregunta.id ? { ...m, turnoId } : m)),
        }));
      }

      const terminal = await leerRespuestaChat(res.body, (texto) => appendToMessage(convId, assistant.id, texto));
      if (terminal.estado === "ok") {
        setAnuncio(terminal.persistencia === "guardada" ? "EDÜKA respondió" : "EDÜKA respondió, pero no pude guardar el turno");
        if (terminal.persistencia === "fallida") setError("No se pudo guardar la respuesta en el historial.");
        return;
      }
      fallar(terminal.estado === "cortado" ? ERRORES.cortada : ERRORES.general);
    } catch (e) {
      if ((e as Error).name === "AbortError") fallar("Detuviste la respuesta.");
      else fallar(!recibida && e instanceof TypeError ? ERRORES.internet : ERRORES.cortada);
    } finally {
      window.removeEventListener("pagehide", alSalir);
      if (abortRef.current === controller) {
        abortRef.current = null;
        setStreamingId((actual) => (actual === assistant.id ? null : actual));
      }
    }
  };

  const abrirQuiz = (apertura: AperturaQuiz = { pedido: "" }) => {
    usuarioInteractuoRef.current = true;
    contextoEnvioRef.current += 1;
    stop();
    setPractica(null);
    setSidebarOpen(false);
    setQuiz({ ...apertura, clave: Date.now() });
  };

  const practicar = (tema: Tema | "elegir") => {
    usuarioInteractuoRef.current = true;
    contextoEnvioRef.current += 1;
    setQuiz(null);
    setPractica(tema);
  };

  /* Los enlaces al quiz dentro de las respuestas (los da EDÜKA) abren el quiz aquí mismo. */
  const enlaceEnChat = (evento: Clic) => {
    if (evento.defaultPrevented || evento.button !== 0 || evento.metaKey || evento.ctrlKey || evento.shiftKey) return;
    const enlace = (evento.target as HTMLElement).closest("a");
    const apertura = enlace && enlaceQuiz(enlace.getAttribute("href") ?? "", window.location.href);
    if (!apertura) return;
    evento.preventDefault();
    abrirQuiz(apertura);
  };

  const send = (text: string, nueva = false) => {
    usuarioInteractuoRef.current = true;
    contextoEnvioRef.current += 1;
    const guiada = pidePasoAPaso(text);
    if (guiada) {
      practicar(guiada);
      return;
    }
    if (pideQuiz(text)) {
      abrirQuiz({ pedido: text.slice(0, 300) });
      return;
    }
    const userMsg: Message = {
      id: uid(),
      role: "user",
      content: text,
      createdAt: Date.now(),
      solicitudId: crypto.randomUUID(),
    };
    let convId = activeId;
    let history: Message[];
    let sesionParaEnviar = active?.sesionId;

    if (!active || nueva) {
      const sesionNueva = crypto.randomUUID();
      const conv: Conversation = {
        id: uid(),
        title: text.slice(0, 40) + (text.length > 40 ? "…" : ""),
        messages: [],
        updatedAt: Date.now(),
        sesionId: sesionNueva,
      };
      guardar(conv);
      setActiveId(conv.id);
      convId = conv.id;
      history = [userMsg];
      sesionParaEnviar = sesionNueva;
    } else {
      history = [...active.messages, userMsg];
    }
    streamReply(convId!, history, sesionParaEnviar);
  };

  const enviarMensaje = async (text: string, archivo?: File): Promise<boolean | string> => {
    usuarioInteractuoRef.current = true;
    const largoTexto = largoMensaje(text);
    if (largoTexto > MAX_MENSAJE) {
      setBorrador({ texto: text, id: Date.now() }); // El compositor ya vació el cuadro: se devuelve lo escrito.
      anunciar(textoContador(largoTexto));
      return false;
    }
    const nueva = nuevaPorPedido.current;
    nuevaPorPedido.current = false;
    if (!archivo) {
      setBorrador(null); // Ya se envió: no vuelve a salir escrito al regresar del quiz.
      send(text, nueva);
      return true;
    }
    const contextoInicial = contextoEnvioRef.current;
    const convInicial = activeIdRef.current;
    setPreparandoAdjunto(true);
    setError(null);
    let payload: AdjuntoPayload;
    try {
      payload = await prepararAdjunto(archivo);
    } catch (err) {
      return err instanceof Error ? err.message : "No se pudo leer el archivo adjunto.";
    } finally {
      if (montadoRef.current) setPreparandoAdjunto(false);
    }
    if (!montadoRef.current || contextoEnvioRef.current !== contextoInicial || activeIdRef.current !== convInicial) {
      return false;
    }

    let previewUrl: string | undefined;
    if (payload.tipo === "imagen" && typeof URL.createObjectURL === "function") {
      previewUrl = URL.createObjectURL(archivo);
      previewUrlsRef.current.push(previewUrl);
    }
    const meta: AdjuntoMensaje = {
      nombre: payload.nombre,
      tipo: payload.tipo,
      tamano: archivo.size,
      ...(previewUrl ? { previewUrl } : {}),
    };
    const consulta = text.trim() || CONSULTA_ADJUNTO_DEFECTO;
    const solicitudId = crypto.randomUUID();
    adjuntosRef.current.set(solicitudId, payload);
    if (adjuntosRef.current.size > 20) {
      const primeraClave = adjuntosRef.current.keys().next().value;
      if (primeraClave) adjuntosRef.current.delete(primeraClave);
    }

    const userMsg: Message = {
      id: uid(),
      role: "user",
      content: consulta,
      createdAt: Date.now(),
      solicitudId,
      adjunto: meta,
    };

    const actual = historialRef.current.find((c) => c.id === activeIdRef.current) ?? null;
    let convId = actual?.id ?? null;
    let history: Message[];
    let sesionParaEnviar = actual?.sesionId;

    if (!actual) {
      const sesionNueva = crypto.randomUUID();
      const tituloBase = text.trim() || payload.nombre;
      const conv: Conversation = {
        id: uid(),
        title: tituloBase.slice(0, 40) + (tituloBase.length > 40 ? "…" : ""),
        messages: [],
        updatedAt: Date.now(),
        sesionId: sesionNueva,
      };
      guardar(conv);
      activeIdRef.current = conv.id; // Un fallo inmediato puede llegar antes del siguiente dibujo.
      setActiveId(conv.id);
      convId = conv.id;
      history = [userMsg];
      sesionParaEnviar = sesionNueva;
    } else {
      history = [...actual.messages, userMsg];
    }

    setBorrador(null);
    void streamReply(convId!, history, sesionParaEnviar, false, payload);
    return true;
  };

  /* «Practicar» desde Tu repaso: /?pedir=... deja el pedido escrito; solo se envía si el alumno lo confirma.
     Un enlace ajeno no puede hablar en nombre del alumno. Al enviarlo, abre una conversación nueva. */
  const pedidoHecho = useRef(false);
  const nuevaPorPedido = useRef(false);
  const [borrador, setBorrador] = useState<{ texto: string; id: number } | null>(null);
  useEffect(() => {
    if (!loaded || pedidoHecho.current) return;
    const url = new URL(window.location.href);
    const pedido = url.searchParams.get("pedir")?.trim().slice(0, 300);
    if (!pedido) return;
    pedidoHecho.current = true;
    usuarioInteractuoRef.current = true;
    url.searchParams.delete("pedir");
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    nuevaPorPedido.current = true;
    setBorrador({ texto: pedido, id: Date.now() });
  }, [loaded]);

  /* Al recargar o volver a EDÜKA se abre el quiz que estaba en pantalla, salvo que el enlace pida otra cosa.
     Va antes que los efectos que leen y quitan esos parámetros. */
  useEffect(() => {
    const parametros = new URLSearchParams(window.location.search);
    if (["pedir", "practicar", "foto", "quiz", "quizId"].some((p) => parametros.has(p))) {
      recordar(null);
      return;
    }
    const id = quizRecordado(usuarioId);
    if (!id) return;
    usuarioInteractuoRef.current = true;
    setQuiz({ pedido: "", id, clave: Date.now(), recordado: true });
  }, [usuarioId, recordar]);

  /* «Paso a paso» desde Tu repaso: /?practicar=<tema> abre la práctica guiada. */
  useEffect(() => {
    const url = new URL(window.location.href);
    const tema = temaPorId(url.searchParams.get("practicar"));
    if (!url.searchParams.has("practicar")) return;
    url.searchParams.delete("practicar");
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    if (tema && tema.id !== SIN_TEMA.id) {
      usuarioInteractuoRef.current = true;
      setPractica(tema);
    }
  }, []);

  /* /quiz redirige aquí con ?quiz=<pedido> o ?quizId=<intento>: el quiz se abre dentro del chat.
     /foto redirige con ?foto: enfoca y resalta el botón adjuntar del compositor. */
  useEffect(() => {
    const url = new URL(window.location.href);
    if (url.searchParams.has("foto")) {
      usuarioInteractuoRef.current = true;
      url.searchParams.delete("foto");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
      setQuiz(null);
      setPractica(null);
      setFocoAdjuntar((n) => n + 1);
      return;
    }
    if (!url.searchParams.has("quiz") && !url.searchParams.has("quizId")) return;
    usuarioInteractuoRef.current = true;
    const pedido = (url.searchParams.get("quiz") ?? "").slice(0, 300);
    const id = url.searchParams.get("quizId") ?? undefined;
    url.searchParams.delete("quiz");
    url.searchParams.delete("quizId");
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    setQuiz({ pedido, ...(id ? { id } : {}), clave: Date.now() });
  }, []);

  const faltaPayloadAdjunto = (msgs: Message[]) => {
    const ultimaPregunta = [...msgs].reverse().find((m) => m.role === "user" && m.interrumpido !== true);
    if (!ultimaPregunta?.adjunto) return false;
    return !ultimaPregunta.solicitudId || !adjuntosRef.current.has(ultimaPregunta.solicitudId);
  };

  const regenerate = () => {
    if (!active) return;
    const msgs = [...active.messages];
    while (msgs.length && msgs[msgs.length - 1].role === "assistant") msgs.pop();
    if (!msgs.length) return;
    if (faltaPayloadAdjunto(msgs)) {
      setError("Vuelve a adjuntar el archivo para regenerar esta respuesta.");
      return;
    }
    streamReply(active.id, msgs, active.sesionId, true);
  };

  const reintentar = () => {
    if (!active || streamingId || abortRef.current) return;
    const msgs = [...active.messages];
    while (msgs.length && msgs[msgs.length - 1].role === "assistant") msgs.pop();
    if (!msgs.length) return;
    // El botón desaparece al pulsarlo: sin esto, el teclado pierde el foco.
    document.getElementById(tituloVista)?.focus({ preventScroll: true });
    // La pregunta que volvió del servidor solo trae el nombre del archivo, escrito en el texto.
    const ultima = msgs[msgs.length - 1];
    if (faltaPayloadAdjunto(msgs) || (!ultima.adjunto && ultima.content.startsWith("[Adjunto: "))) {
      setError("Vuelve a adjuntar el archivo para reintentar.");
      return;
    }
    streamReply(active.id, msgs, active.sesionId, false);
  };

  const stop = () => abortRef.current?.abort();

  const anunciar = useCallback((texto: string) => {
    if (anuncioTimerRef.current) {
      clearTimeout(anuncioTimerRef.current);
      anuncioTimerRef.current = null;
    }
    if (texto && anuncioRef.current === texto) {
      // Fuerza el cambio del DOM para que lectores de pantalla vuelvan a anunciar mensajes repetidos.
      anuncioRef.current = "";
      setAnuncio("");
      anuncioTimerRef.current = setTimeout(() => {
        anuncioTimerRef.current = null;
        if (!montadoRef.current) return;
        anuncioRef.current = texto;
        setAnuncio(texto);
      }, 0);
      return;
    }
    anuncioRef.current = texto;
    setAnuncio(texto);
  }, []);

  // Largo de lo escrito, leído del cuadro. Al lector de pantalla se le avisa al cambiar de tramo, no en cada tecla.
  const cajaRef = useRef<HTMLDivElement>(null);
  const largoRef = useRef(0);
  const [largo, setLargo] = useState(0);
  const medir = useCallback(() => {
    const nuevo = largoMensaje(cajaRef.current?.querySelector("textarea")?.value ?? "");
    if (tramoContador(nuevo) !== tramoContador(largoRef.current)) anunciar(textoContador(nuevo));
    largoRef.current = nuevo;
    setLargo(nuevo);
  }, [anunciar]);
  const marcarPendiente = useCallback((hay: boolean) => {
    borradorPendienteRef.current = hay;
    medir();
  }, [medir]);
  // El borrador devuelto sigue lo que se escribe: al volver del quiz o la práctica no reaparece el texto viejo.
  const alEscribir = () => {
    medir();
    const texto = cajaRef.current?.querySelector("textarea")?.value ?? "";
    setBorrador((actual) => (actual && actual.texto !== texto ? { ...actual, texto } : actual));
  };

  useEffect(() => {
    montadoRef.current = true;
    const timers = timersValoracionRef.current;
    const urls = previewUrlsRef.current;
    return () => {
      montadoRef.current = false;
      for (const timer of timers.values()) clearTimeout(timer);
      timers.clear();
      if (typeof URL.revokeObjectURL === "function") {
        for (const url of urls) URL.revokeObjectURL(url);
      }
      urls.length = 0;
      if (anuncioTimerRef.current) {
        clearTimeout(anuncioTimerRef.current);
        anuncioTimerRef.current = null;
      }
    };
  }, []);

  // 👍/👎: se marca enseguida y se revierte si el servidor no lo guarda.
  // Estable entre renders: así el streaming no vuelve a dibujar todas las burbujas.
  const valorar = useCallback(async (msgId: string, turnoId: string, valor: 1 | -1 | null) => {
    if (valorandoRef.current.has(msgId)) return;
    const conv = historialRef.current.find((c) => c.messages.some((m) => m.id === msgId));
    if (!conv) return;
    const convId = conv.id;
    const previo = conv.messages.find((m) => m.id === msgId)?.valoracion;
    const limpiarTimer = () => {
      const actual = timersValoracionRef.current.get(msgId);
      if (actual) {
        clearTimeout(actual);
        timersValoracionRef.current.delete(msgId);
      }
    };
    const fijar = (v: 1 | -1 | undefined) =>
      updateConv(convId, (c) => ({
        ...c,
        messages: c.messages.map((m) => {
          if (m.id !== msgId) return m;
          if (v === undefined) {
            const { valoracion: _omit, ...resto } = m;
            return resto;
          }
          return { ...m, valoracion: v };
        }),
      }));

    limpiarTimer();
    valorandoRef.current.add(msgId);
    valoradosLocalRef.current.add(msgId);
    fijar(valor ?? undefined);
    setEstadosValoracion((prev) => ({ ...prev, [msgId]: { tipo: "guardando" } }));
    try {
      const res = await fetch("/api/valoracion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ turnoId, valor }),
      });
      if (!res.ok) throw new Error();
      guardadosSesionRef.current.add(msgId);
      if (!montadoRef.current) return;
      const textoVisible = valor === null ? "Valoración quitada" : "Gracias por tu valoración";
      setEstadosValoracion((prev) => ({ ...prev, [msgId]: { tipo: "guardada", texto: textoVisible } }));
      if (activeIdRef.current === convId) {
        anunciar(valor === null ? "Valoración quitada" : "Gracias, quedó registrada tu valoración");
      }
      const timer = setTimeout(() => {
        timersValoracionRef.current.delete(msgId);
        if (!montadoRef.current) return;
        setEstadosValoracion((prev) => {
          if (prev[msgId]?.tipo !== "guardada") return prev;
          const { [msgId]: _omit, ...resto } = prev;
          return resto;
        });
      }, 4000);
      timersValoracionRef.current.set(msgId, timer);
    } catch {
      fijar(previo);
      if (!guardadosSesionRef.current.has(msgId)) valoradosLocalRef.current.delete(msgId);
      if (!montadoRef.current) return;
      const errorTexto = "No se pudo guardar tu valoración. Intenta de nuevo.";
      setEstadosValoracion((prev) => ({
        ...prev,
        [msgId]: { tipo: "error", texto: errorTexto },
      }));
      if (activeIdRef.current === convId) anunciar(errorTexto);
    } finally {
      valorandoRef.current.delete(msgId);
    }
  }, [anunciar, updateConv]);

  const cambiarConversacion = (id: string | null) => {
    usuarioInteractuoRef.current = true;
    contextoEnvioRef.current += 1;
    nuevaPorPedido.current = false;
    stop();
    const cierre = alCambiarConversacion({ quiz, practica });
    if (cierre.guardarIntento) guardarQuiz.current?.();
    setQuiz(cierre.quiz);
    setPractica(cierre.practica);
    setActiveId(id);
    setError(null);
    stickToBottom.current = true;
    for (const timer of timersValoracionRef.current.values()) clearTimeout(timer);
    timersValoracionRef.current.clear();
    // Conservar los estados en vuelo («guardando») para que al volver los botones reflejen el bloqueo real.
    setEstadosValoracion((prev) => {
      const enVuelo = Object.entries(prev).filter(([, estado]) => estado.tipo === "guardando");
      return enVuelo.length ? Object.fromEntries(enVuelo) : {};
    });
    setSidebarOpen(false);
  };

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {}
  };

  const isStreaming = streamingId !== null;
  // También al volver a abrir la página: lo que quedó sin respuesta completa se puede pedir otra vez.
  const ultimo = messages.at(-1);
  // Una respuesta vacía puede estar llegando a otra pestaña: se ofrece reintentar cuando ya no puede llegar.
  const vacia = ultimo?.role === "assistant" && !ultimo.content ? ultimo.id : null;
  const vaciaDesde = ultimo?.createdAt ?? 0;
  const [vencida, setVencida] = useState<string | null>(null);
  useEffect(() => {
    if (!vacia) return;
    const timer = setTimeout(() => setVencida(vacia), Math.max(0, vaciaDesde + ESPERA_RESPUESTA_MS - Date.now()));
    return () => clearTimeout(timer);
  }, [vacia, vaciaDesde]);
  const sinRespuesta = historialListo && !isStreaming && !preparandoAdjunto && ultimo
    && (ultimo.role === "user" || ultimo.interrumpido || (vacia !== null && vacia === vencida));
  const ultimoTurnoId = [...messages].reverse().find((m) => m.turnoId)?.turnoId;
  const contextoSugerencia: ContextoSugerencia = quiz
    ? { pantalla: "quiz", ...contextoQuiz }
    : practica
      ? { pantalla: "practica", ...contextoPractica, ...(practica !== "elegir" ? { tema: practica.id } : {}) }
      : { pantalla: "chat", ...(ultimoTurnoId ? { turnoId: ultimoTurnoId } : {}) };

  const continuarQuiz = (id: string) => {
    // El cuadro se desmonta con el quiz abierto: lo escrito vuelve como borrador.
    const texto = cajaRef.current?.querySelector("textarea")?.value;
    if (texto) setBorrador({ texto, id: Date.now() });
    abrirQuiz({ pedido: "", id });
  };
  const avisoQuiz = quizPendiente && (
    <div className="practica-msg info quiz-en-curso" role="status">
      <p>Tienes un quiz en curso</p>
      <button type="button" className="practica-btn principal" onClick={() => continuarQuiz(quizPendiente)}>Continuar</button>
    </div>
  );

  return (
    <div className="pluma-shell">
      <header className="pluma-header">
        <div className="pluma-header-content">
          <a
            href="#chat"
            className="pluma-brand"
            aria-label="EDÜKA, ir al chat"
            onClick={(evento) => {
              evento.preventDefault();
              document.getElementById(tituloVista)?.focus({ preventScroll: true });
            }}
          >
            <span className="pluma-brand-icon"><AvatarEduka /></span>
            <span>
              <NombreEduka tono="claro" className="pluma-brand-name" />
              <small>Propedéutico en Lenguaje · Universidad del Pacífico</small>
            </span>
          </a>
          <div className="pluma-header-actions">
            <button type="button" className="pluma-exit" onClick={() => abrirQuiz()}
              title="Practica con un quiz o un simulacro de examen">Quiz</button>
            <button type="button" className="pluma-exit" onClick={() => { stop(); practicar("elegir"); }}
              title="Practica un tema con preguntas guiadas">Practicar</button>
            <a href="/repaso" className="pluma-exit" title="Tus temas, tus prácticas y qué repasar">Mi repaso</a>
            <BotonSugerencia contexto={contextoSugerencia} variante="cabecera" />
            <button type="button" className="pluma-icon-button" onClick={toggleTheme}
              aria-label={dark ? "Activar modo claro" : "Activar modo oscuro"}
              title={dark ? "Modo claro" : "Modo oscuro"}>
              {dark ? <SunIcon className="h-5 w-5" /> : <MoonIcon className="h-5 w-5" />}
            </button>
            {/* Salir borra la copia del navegador; al volver a entrar, el historial se recupera del servidor. */}
            <FormSalir alSalir={stop}>
              <button type="submit" className="pluma-exit">Salir</button>
            </FormSalir>
          </div>
        </div>
      </header>

      <main className="pluma-main">
        <section id="chat" className="pluma-panel pluma-chat-panel" aria-labelledby={tituloVista}>
          <Sidebar
            conversations={conversations}
            activeId={activeId}
            open={sidebarOpen}
            onSelect={cambiarConversacion}
            onNew={() => cambiarConversacion(null)}
            onClose={() => setSidebarOpen(false)}
          />

          {quiz ? (
            <div className="pluma-chat-inner">
              <div className="scroll-thin pluma-chat-scroll">
                <QuizPractico key={quiz.clave} pedido={quiz.pedido} idInicial={quiz.id} onSalir={() => setQuiz(null)}
                  guardarAlCerrar={guardarQuiz} onContexto={setContextoQuiz} onEnCurso={recordar}
                  onNoExiste={quiz.recordado ? () => setQuiz(null) : undefined} />
              </div>
            </div>
          ) : practica ? (
            <div className="pluma-chat-inner">
              <div className="scroll-thin pluma-chat-scroll">
                {practica === "elegir" ? (
                  <SelectorTema fecha={inicio?.fecha} onElegir={setPractica} onCerrar={() => setPractica(null)} />
                ) : (
                  <Practica key={practica.id} tema={practica} onSalir={() => setPractica(null)} onOtro={() => setPractica("elegir")}
                    onQuiz={(pedido) => abrirQuiz({ pedido })} onContexto={setContextoPractica} />
                )}
              </div>
            </div>
          ) : (
          <div className="pluma-chat-inner">
            <div className="pluma-chat-toolbar">
              <button type="button" onClick={() => setSidebarOpen(true)}
                className="pluma-history-toggle" aria-label="Abrir historial" aria-expanded={sidebarOpen}>
                <MenuIcon className="h-5 w-5" />
              </button>
              <h1 id="chat-title" tabIndex={-1} className="truncate">
                {active?.title ?? "Nueva conversación"}
              </h1>
            </div>

            {messages.length > 0 && avisoQuiz}
            <div ref={scrollRef} onScroll={onScroll} onClick={enlaceEnChat} className="scroll-thin pluma-chat-scroll">
              {messages.length === 0 ? (<>
                {avisoQuiz}
                <Inicio usuarioId={usuarioId} datos={inicio} listo={historialListo} onPick={send} onPracticar={practicar}
                  onQuiz={(pedido) => abrirQuiz({ pedido })} />
              </>) : (
                <div className="pluma-chat-content space-y-6">
                  {messages.map((m, i) => {
                    const previa = m.role === "assistant" && !m.interrumpido ? messages[i - 1] : undefined;
                    const turnoId = previa?.role === "user" ? previa.turnoId : undefined;
                    const valorable = puedeValorarRespuesta(m.interrumpido, m.id !== streamingId ? turnoId : undefined);
                    const puedeRegenerar = !isStreaming && !m.interrumpido && (
                      !previa?.adjunto || Boolean(previa.solicitudId && adjuntosRef.current.has(previa.solicitudId))
                    );
                    return (
                      <MessageBubble
                        key={m.id}
                        message={m}
                        streaming={m.id === streamingId}
                        isLast={i === messages.length - 1}
                        onRegenerate={puedeRegenerar ? regenerate : undefined}
                        turnoValorable={valorable ? turnoId : undefined}
                        onValorar={valorar}
                        estadoValoracion={estadosValoracion[m.id]}
                      />
                    );
                  })}
                  {puesto !== null && <p role="status" className="practica-msg info">{textoEspera(puesto)}</p>}
                  {!isStreaming && <Oferta messages={messages} onPracticar={practicar} />}
                  {error && (
                    <div role="alert" className="flex flex-wrap items-center gap-x-5 rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
                      {error}{" "}
                      <span className="flex gap-x-5">
                        {error === ERRORES.sesion && (
                          <><a href="/login" target="_blank" rel="noopener" className="inline-flex min-h-11 items-center font-medium underline">Entra otra vez</a>{" "}</>
                        )}
                        <button type="button" onClick={reintentar} className="min-h-11 font-medium underline">Reintentar</button>
                      </span>
                    </div>
                  )}
                  {!error && sinRespuesta && (
                    <button type="button" onClick={reintentar} className="min-h-11 text-sm font-medium underline">Reintentar</button>
                  )}
                </div>
              )}
            </div>

            <div ref={cajaRef} onChange={alEscribir} className="contents">
              {textoContador(largo) && (
                <p className={`mx-auto w-full max-w-[52rem] shrink-0 px-[clamp(1rem,4vw,2rem)] pt-2 text-right text-sm ${
                  largo > MAX_MENSAJE ? "text-red-700 dark:text-red-300" : "text-[var(--pluma-muted)]"}`}>
                  {textoContador(largo)}
                </p>
              )}
              <Composer
                onSend={enviarMensaje}
                onStop={stop}
                isStreaming={isStreaming}
                visible
                preparando={preparandoAdjunto}
                focoAdjuntar={focoAdjuntar}
                borrador={borrador}
                onActividad={marcarActividad}
                onPendiente={marcarPendiente}
              />
            </div>
            <p className="sr-only" aria-live="polite">{anuncio}</p>
          </div>
          )}
        </section>

      </main>
    </div>
  );
}

// Tras una explicación, EDÜKA ofrece practicar el tema paso a paso (sin tocar el prompt).
function Oferta({ messages, onPracticar }: { messages: Message[]; onPracticar: (tema: Tema) => void }) {
  const ultima = messages.at(-1);
  if (ultima?.role !== "assistant" || !ultima.content || ultima.interrumpido) return null;
  const pregunta = [...messages].reverse().find((m) => m.role === "user")?.content ?? "";
  if (PALABRA_QUIZ.test(pregunta) || /^Pregunta \d+ de \d+/m.test(ultima.content)) return null;
  const tema = temaDeTexto(pregunta);
  if (!tema) return null;
  return (
    <div className="pluma-oferta">
      <span>¿Lo practicamos con preguntas guiadas?</span>
      <button type="button" className="practica-btn" onClick={() => onPracticar(tema)}>
        Practicar «{tema.nombre}» paso a paso
      </button>
    </div>
  );
}
