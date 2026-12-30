import path from "node:path";
import { respuestaApagada } from "@/lib/apagado";
import { anonimizar, anonimizarSesion, SIN_TERCEROS } from "@/lib/anonimizar";
import { avisoVigente } from "@/lib/aviso";
import { turnoPrueba, type TurnoPrueba } from "@/lib/fecha-prueba";
import { armarHistorial } from "@/lib/historial";
import { validarCuerpo, type AdjuntoValido, type MensajeValido } from "@/lib/validar";
import { cupoChat, ejecutarPython, mensajeAlumno } from "@/lib/pluma-proceso";
import { abrirFlujo, usarServidor } from "@/lib/pluma-servicio";
import { conTurno, type Cupo } from "@/lib/cupo";
import { leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { trasReemplazo } from "@/lib/reemplazo";
import { NDJSON_CHAT, type EventoChat, type Persistencia, type TerminalChat } from "@/lib/flujo-chat";
import type { Json } from "@/lib/supabase/database.types";
import { createClient } from "@/lib/supabase/server";
import { crearServicio } from "@/lib/supabase/servicio";
import { intentoDeBloqueo, registrarIntento } from "@/lib/registro-seguridad";

export const runtime = "nodejs";
export const maxDuration = 120;

const RESPONDER =
  process.env.PLUMA_SCRIPT ??
  path.resolve(process.cwd(), "..", "workflow/arquitectura/material/responder_pluma.py");

type Pasaje = { page: number; title: string };
type Respuesta = {
  texto?: string;
  pasajes?: Pasaje[];
  traza_pasajes?: Record<string, Json>;
  latencia_ms?: number;
  prueba?: unknown;
  politica?: string;
  bloqueo?: string;
  bloqueo_categoria?: string;
};

// Si la base aún no tiene la columna nueva (migración pendiente), PostgREST
// responde PGRST204 o 42703: se guarda el turno sin ella en vez de perderlo.
const COLUMNA_FALTANTE = new Set(["PGRST204", "42703"]);

// Con qué versión de EDÜKA se dio la respuesta, para comparar antes y después de un cambio: commit publicado y flujo.
function versionPublicada(): string | null {
  return [process.env.RENDER_GIT_COMMIT?.slice(0, 7), process.env.PLUMA_FLUJO].filter(Boolean).join(" ") || null;
}

const textHeaders = {
  "Content-Type": "text/plain; charset=utf-8",
  "Cache-Control": "no-cache",
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const EN_CURSO = "Todavía estoy respondiendo tu mensaje anterior. Espera a que termine y vuelve a enviar este.";
const MAX_CUERPO_CHAT = 5_000_000;

// Arranca la consulta (también si es un builder de Supabase) y evita rechazos sin capturar si luego se descarta.
function adelantar<T>(consulta: PromiseLike<T>): Promise<T> {
  const promesa = Promise.resolve(consulta);
  promesa.catch(() => {});
  return promesa;
}

function subDeToken(token: unknown) {
  if (typeof token !== "string") return undefined;
  const partes = token.split(".");
  if (partes.length !== 3 || !partes[1]) return undefined;
  try {
    const { sub } = JSON.parse(Buffer.from(partes[1], "base64url").toString("utf8"));
    return typeof sub === "string" ? sub || undefined : undefined;
  } catch {
    return undefined;
  }
}

export async function POST(req: Request) {
  // Interruptor de mantenimiento: antes del cuerpo, del cupo, de la concurrencia y del motor.
  const enPausa = respuestaApagada("chat");
  if (enPausa) return enPausa;
  const leido = await leerJsonAcotado(req, MAX_CUERPO_CHAT);
  if (!leido.ok) {
    return new Response(leido.status === 413 ? "El archivo adjunto es demasiado grande." : "Cuerpo inválido", {
      status: leido.status,
    });
  }
  const body = leido.body;
  const validado = validarCuerpo(body);
  if (!validado.ok) return new Response("Cuerpo inválido", { status: 400 });

  const supabase = await createClient();
  const sesionId = UUID.test(validado.sesionId) ? validado.sesionId : validado.solicitudId ?? crypto.randomUUID();
  const leerPerfil = (userId: string) => supabase
    .from("perfiles")
    .select("rol, es_demo, consentimiento_en, consentimiento_version")
    .eq("user_id", userId)
    .maybeSingle();
  const leerCurso = () => supabase.from("cursos").select("id").limit(1).maybeSingle();
  const leerSesion = (userId: string) => supabase
    .from("sesiones")
    .select("id")
    .eq("id", sesionId)
    .eq("user_id", userId)
    .maybeSingle();

  // Adelanto solo para lanzar las lecturas a la vez; la identidad siempre la confirma getUser.
  let adelanto: string | undefined;
  try {
    const sesion = await supabase.auth.getSession?.();
    if (!sesion?.error) adelanto = subDeToken(sesion?.data?.session?.access_token);
  } catch {}
  const authP = Promise.resolve(supabase.auth.getUser()).catch(() => null);
  const perfilP = adelanto ? adelantar(leerPerfil(adelanto)) : null;
  const cursoP = adelanto ? adelantar(leerCurso()) : null;
  const sesionP = adelanto ? adelantar(leerSesion(adelanto)) : null;

  const auth = await authP;
  const user = auth && !auth.error ? auth.data?.user ?? null : null;
  if (!user) return new Response("Entra con tu correo de la universidad", { status: 401 });

  const coincide = Boolean(adelanto && user.id === adelanto);
  const perfilFinalP = coincide && perfilP ? perfilP : adelantar(leerPerfil(user.id));
  const cursoFinalP = coincide && cursoP ? cursoP : adelantar(leerCurso());
  const sesionFinalP = coincide && sesionP ? sesionP : adelantar(leerSesion(user.id));

  const { data: perfil, error: errorPerfil } = await perfilFinalP;
  if (errorPerfil) {
    console.error("aviso perfil", errorPerfil.code);
    return Response.json({ error: "No pude comprobar tu cuenta. Inténtalo otra vez." }, {
      status: 503,
      headers: { "Cache-Control": "no-store" },
    });
  }
  if (!avisoVigente(perfil)) {
    return Response.json({ error: "aviso" }, { status: 403, headers: { "Cache-Control": "no-store" } });
  }
  // Un alumno ocupa a lo más un lugar (en curso o en la cola): no puede dejar al resto sin chat.
  const turno = cupoChat.pedir(user.id, req.signal);
  if (!turno) return new Response(EN_CURSO, { status: 429 });
  return conTurno(req, turno, async (cupo: Cupo) => {
    const servicio = crearServicio();
    const escritura = servicio ?? supabase;
    const { data: curso, error: errorCurso } = await cursoFinalP;
    if (errorCurso || !curso) return new Response("No hay curso configurado", { status: 500 });

    const { data: propia, error: errorPropia } = await sesionFinalP;
    if (errorPropia) {
      console.error("chat sesion", errorPropia.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }
    if (!propia) {
      const fila = {
        id: sesionId,
        user_id: user.id,
        curso_id: curso.id,
        de_docente: perfil?.rol === "docente",
        de_demo: perfil?.es_demo === true,
      };
      const { error } = await supabase.from("sesiones").insert(fila);
      // Dos intentos simultáneos pueden crear la misma conversación. Solo reutilizamos la propia.
      if (error && (error.code !== "23505" || !(await leerSesion(user.id)).data)) {
        console.error("chat crear sesion", error.code);
        return new Response("No se pudo abrir la conversación", { status: 500 });
      }
    }

    const leerHistorial = () => supabase
      .from("turnos")
      .select("id, rol, texto_anonimizado")
      .eq("sesion_id", sesionId)
      .order("creado", { ascending: false })
      .order("id", { ascending: false })
      .limit(19);
    const { data: previos, error: errorPrevios } = await leerHistorial();
    if (errorPrevios) {
      console.error("chat historial", errorPrevios.code);
      return new Response("No se pudo recuperar el historial", { status: 500 });
    }
    const ultimo = validado.messages.at(-1)!;
    const textoAnonimo = textoTurnoAnonimo(ultimo.content, validado.adjunto);
    const guardados = previos ?? [];
    const ultimoUsuario = guardados.find((fila) => fila.rol === "user");
    const idPedido = validado.turnoId ?? validado.solicitudId;
    const reutiliza = Boolean(idPedido && ultimoUsuario?.id === idPedido);
    if ((validado.regenerar || validado.turnoId) && !reutiliza) {
      return new Response("No hay una respuesta que regenerar", { status: 400 });
    }
    if (reutiliza && ultimoUsuario?.texto_anonimizado !== textoAnonimo) {
      if (!validado.adjunto && ultimoUsuario?.texto_anonimizado?.startsWith("[Adjunto: ")) {
        return new Response("Vuelve a adjuntar el archivo para reintentar.", { status: 409 });
      }
      return new Response("La pregunta no coincide con la guardada", { status: 409 });
    }
    // Al motor (y a OpenAI) solo llega la versión anonimizada, igual que la que se guarda.
    const consultaMotor = anonimizar(ultimo.content);
    let historial: MensajeValido[] = armarHistorial(guardados, consultaMotor, reutiliza);

    const reservaP = adelantar(supabase.rpc("reservar_uso"));
    const pruebaP = adelantar(supabase.rpc("leer_prueba", { p_sesion: sesionId }));
    const { data: reservado, error: errorReserva } = await reservaP;
    if (errorReserva) {
      console.error("chat cupo", errorReserva.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }
    if (reservado !== true) {
      void registrarIntento({ tipo: "cupo", ruta: "chat", usuarioId: user.id }, servicio);
      return new Response("Llegaste al máximo de mensajes de esta hora", { status: 429 });
    }

    const { data: prueba, error: errorPrueba } = await pruebaP;
    if (errorPrueba) {
      console.error("chat leer_prueba", errorPrueba.code);
      return new Response("No se pudo abrir el chat", { status: 500 });
    }

    const preguntaId = idPedido ?? crypto.randomUUID();
    const cabeceras = { "x-sesion-id": sesionId, "x-turno-id": preguntaId };
    if (!reutiliza) {
      const usuario = await escritura.from("turnos").insert({
        id: preguntaId,
        sesion_id: sesionId,
        rol: "user",
        texto_anonimizado: textoAnonimo,
      });
      if (usuario.error?.code === "23505") {
        // Volvemos a leer por si otro intento guardó la pregunta mientras se abría este.
        const { data: recientes, error } = await leerHistorial();
        if (error) {
          console.error("chat leer turno alumno", error.code);
          return new Response("No se pudo recuperar la pregunta", { status: 500 });
        }
        const existente = recientes?.find((fila) => fila.rol === "user");
        if (existente?.id !== preguntaId || existente.texto_anonimizado !== textoAnonimo) {
          return new Response("La pregunta ya pertenece a otro intento", { status: 409 });
        }
        historial = armarHistorial(recientes ?? [], consultaMotor, true);
      } else if (usuario.error) {
        console.error("chat turno alumno", usuario.error.code);
        return new Response("No se pudo guardar tu pregunta", { status: 500 });
      }
    }
    const ndjson = req.headers.get("accept")?.split(",").some((tipo) => tipo.trim() === NDJSON_CHAT) ?? false;
    const turnoFecha = await turnoPrueba(perfil);
    const entregar = usarServidor() ? responderServidor : responder;
    return cupo.retener(await entregar(historial, req.signal, validado.regenerar ? paraRegenerar(estadoDe(prueba)) : estadoDe(prueba), validado.adjunto, turnoFecha, cabeceras, ndjson, async (respuesta) => {
      // T15: el motor bloqueó el turno (detector o filtro de salida). Sin texto y sin esperar el guardado.
      const intento = intentoDeBloqueo(respuesta.bloqueo, respuesta.bloqueo_categoria);
      if (intento) void registrarIntento({ ...intento, ruta: "chat", usuarioId: user.id }, servicio);
      const base = {
        sesion_id: sesionId,
        rol: "assistant" as const,
        texto_anonimizado: anonimizar(respuesta.texto ?? "", SIN_TERCEROS),
        paginas_recuperadas: { recuperados: respuesta.pasajes ?? [], ...("traza_pasajes" in respuesta ? respuesta.traza_pasajes as Record<string, Json> : {}), pregunta_id: preguntaId },
        latencia_ms: respuesta.latencia_ms ?? null,
      };
      // version y pregunta_id exigen su migración; si la columna aún no está, se guarda igual el turno.
      const intentos = [
        { ...base, politica: respuesta.politica ?? null, pregunta_id: preguntaId, version: versionPublicada() },
        { ...base, politica: respuesta.politica ?? null, pregunta_id: preguntaId },
        { ...base, politica: respuesta.politica ?? null },
        base,
      ];
      let asistente = await escritura.from("turnos").insert(intentos[0]);
      for (let i = 1; i < intentos.length && asistente.error && COLUMNA_FALTANTE.has(asistente.error.code); i += 1) {
        asistente = await escritura.from("turnos").insert(intentos[i]);
      }
      if (asistente.error) {
        console.error("chat turno pluma", asistente.error.code);
        return "fallida";
      }
      if (validado.regenerar && reutiliza) {
        // Solo al persistir la nueva respuesta se borra la valoración de la anterior.
        const limpiar = await escritura.from("turnos").update({ valoracion: null }).eq("id", preguntaId);
        if (limpiar.error && !COLUMNA_FALTANTE.has(limpiar.error.code)) {
          console.error("chat limpiar valoracion", limpiar.error.code);
        }
      }
      if (!validado.regenerar && respuesta.prueba != null) {
        // El cliente ya no puede escribir el avance: lo valida y anonimiza el servidor.
        const estado = respuesta.prueba;
        const guardada = servicio && typeof estado === "object" && !Array.isArray(estado)
          ? await servicio.rpc("guardar_prueba_servidor", {
            p_sesion: sesionId,
            p_usuario: user.id,
            p_estado: anonimizarSesion(estado) as Json,
            p_version: versionDe(prueba) ?? undefined,
          })
          : null;
        if (!guardada || guardada.error) {
          console.error("chat guardar_prueba", guardada?.error?.code ?? "servicio o estado inválidos");
          respuesta.texto = `${respuesta.texto ?? ""}\n\nNo pude guardar el avance de la prueba.`;
          // El turno ya está en la sesión. Marcarlo fallido haría que Reintentar genere otra respuesta.
          return "guardada";
        }
      }
      return "guardada";
    }));
  });
}

type GuardarRespuesta = (respuesta: Respuesta) => Promise<Persistencia>;

function textoTurnoAnonimo(consulta: string, adjunto: AdjuntoValido | null): string {
  const consultaAnon = anonimizar(consulta);
  if (!adjunto) return consultaAnon;
  const nombreAnon = anonimizar(adjunto.nombre).replace(/[\r\n\]]+/g, " ").trim() || "archivo";
  return `[Adjunto: ${nombreAnon}]\n${consultaAnon}`;
}

/** El nombre y el texto del adjunto van anonimizados. Las imágenes y el .docx van tal cual (no se leen aquí). */
function adjuntoMotor(adjunto: AdjuntoValido): AdjuntoValido {
  const nombre = anonimizar(adjunto.nombre);
  if ((adjunto.tipo === "texto" || adjunto.tipo === "pdf") && adjunto.texto) {
    return { ...adjunto, nombre, texto: anonimizar(adjunto.texto) };
  }
  return { ...adjunto, nombre };
}

function cuerpoMotor(
  messages: MensajeValido[],
  prueba: unknown,
  adjunto: AdjuntoValido | null,
  turno: TurnoPrueba,
): string {
  return JSON.stringify({
    messages,
    prueba: prueba ?? null,
    ...(adjunto ? { adjunto: adjuntoMotor(adjunto) } : {}),
    ...turno,
  });
}

async function responder(
  messages: MensajeValido[],
  signal: AbortSignal,
  prueba: unknown,
  adjunto: AdjuntoValido | null,
  turno: TurnoPrueba,
  cabeceras: Record<string, string>,
  ndjson: boolean,
  guardar: GuardarRespuesta,
) {
  const salida = await ejecutarPython(RESPONDER, cuerpoMotor(messages, prueba, adjunto, turno), signal);
  if (salida.errorArranque) console.error("chat arranque", salida.errorArranque);
  if (signal.aborted) return new Response(null, { status: 499 });
  if (salida.code !== 0 || !salida.stdout.trim()) {
    console.error("chat python", salida.code);
    return new Response(mensajeAlumno(salida.code), { status: 500, headers: cabeceras });
  }
  let data: Respuesta;
  try {
    data = JSON.parse(salida.stdout) as Respuesta;
  } catch {
    console.error("chat json");
    return new Response(mensajeAlumno(salida.code), { status: 500, headers: cabeceras });
  }
  const texto = data.texto ?? "";
  if (!texto.trim()) return new Response(mensajeAlumno(salida.code), { status: 500, headers: cabeceras });
  const persistencia = await guardarSeguro(guardar, data);
  return emitir(cabeceras, ndjson, (mostrar) => {
    mostrar(data.texto ?? texto);
    return { tipo: "fin", estado: "ok", persistencia };
  });
}

async function responderServidor(
  messages: MensajeValido[],
  signal: AbortSignal,
  prueba: unknown,
  adjunto: AdjuntoValido | null,
  turno: TurnoPrueba,
  cabeceras: Record<string, string>,
  ndjson: boolean,
  guardar: GuardarRespuesta,
) {
  let flujo: Awaited<ReturnType<typeof abrirFlujo>>;
  try {
    flujo = await abrirFlujo(cuerpoMotor(messages, prueba, adjunto, turno), signal);
  } catch {
    if (signal.aborted) return new Response(null, { status: 499, headers: cabeceras });
    console.error("chat servidor");
    return new Response(mensajeAlumno(null), { status: 500, headers: cabeceras });
  }
  const lector = flujo.cuerpo.getReader();
  const cancelar = () => lector.cancel().catch(() => {});
  if (signal.aborted) {
    await cancelar();
    await flujo.fin;
    return new Response(null, { status: 499, headers: cabeceras });
  }
  return emitir(cabeceras, ndjson, async (mostrar) => {
    const decoder = new TextDecoder();
    let recibido = "";
    let falloLectura = false;
    try {
      while (!signal.aborted) {
        const { done, value } = await lector.read();
        if (done) break;
        const trozo = decoder.decode(value, { stream: true });
        recibido = trasReemplazo(recibido + trozo);
        mostrar(trozo);
      }
    } catch {
      falloLectura = true;
    } finally {
      if (falloLectura || signal.aborted) await cancelar();
    }
    const data = await flujo.fin;
    if (signal.aborted) return { tipo: "fin", estado: "cortado" };
    if (falloLectura) return { tipo: "fin", estado: "error" };
    if (data.estado === "cortado") {
      // El tramo ya se mostró. Si hay texto, queda en la sesión para que «sigue» lo encuentre.
      // El terminal sigue en cortado: la burbuja no queda como respuesta completa.
      if (typeof data.texto === "string" && data.texto.trim()) {
        await guardarSeguro(guardar, data);
        const extra = data.texto.slice(recibido.length);
        if (extra) mostrar(extra);
      }
      return { tipo: "fin", estado: "cortado" };
    }
    if (data.estado !== "ok") return { tipo: "fin", estado: data.estado };
    if (!data.texto.trim()) return { tipo: "fin", estado: "error" };
    const persistencia = await guardarSeguro(guardar, data);
    // El guardado puede añadir un aviso al final del texto.
    const extra = data.texto.slice(recibido.length);
    if (extra) mostrar(extra);
    return { tipo: "fin", estado: "ok", persistencia };
  }, cancelar);
}

async function guardarSeguro(guardar: GuardarRespuesta, data: Respuesta): Promise<Persistencia> {
  try {
    return await guardar(data);
  } catch {
    console.error("chat guardar respuesta");
    return "fallida";
  }
}

function emitir(
  cabeceras: Record<string, string>,
  ndjson: boolean,
  producir: (mostrar: (texto: string) => void) => TerminalChat | Promise<TerminalChat>,
  cancelar?: () => Promise<void>,
) {
  const encoder = new TextEncoder();
  let cancelado = false;
  return new Response(new ReadableStream({
    async start(controller) {
      const evento = (dato: EventoChat) => controller.enqueue(encoder.encode(JSON.stringify(dato) + "\n"));
      const mostrar = (texto: string) => {
        if (!texto || cancelado) return;
        if (ndjson) evento({ tipo: "trozo", texto });
        else controller.enqueue(encoder.encode(texto));
      };
      let terminal: TerminalChat;
      try {
        terminal = await producir(mostrar);
      } catch {
        console.error("chat flujo");
        terminal = { tipo: "fin", estado: "error" };
      }
      if (cancelado) return;
      if (ndjson) evento(terminal);
      else if (terminal.estado !== "ok") {
        controller.error(new Error(terminal.estado));
        return;
      } else if (terminal.persistencia === "fallida") {
        mostrar("\n\nNo se pudo guardar la respuesta en el historial.");
      }
      controller.close();
    },
    cancel() {
      cancelado = true;
      return cancelar?.();
    },
  }), { headers: { ...textHeaders, ...cabeceras, ...(ndjson ? { "Content-Type": `${NDJSON_CHAT}; charset=utf-8` } : {}) } });
}

function estadoDe(prueba: unknown): unknown {
  if (prueba && typeof prueba === "object" && "estado" in prueba) return prueba.estado;
  return prueba;
}

/**
 * Al regenerar, el motor recibe el texto en revisión y el que quedó aparte (el del archivo no está en ningún otro lado) y la
 * memoria del ejercicio de antes de ese turno (la del agente y la mesa del tutor): la de después lo contaría dos veces. El quiz no.
 */
function paraRegenerar(estado: unknown): unknown {
  if (!estado || typeof estado !== "object") return null;
  const { agente, tutor } = estado as { agente?: { antes?: unknown } | null; tutor?: { antes?: unknown } | null };
  const pedido = {
    ...("revision" in estado && { revision: estado.revision, ...("revision_aparte" in estado && { revision_aparte: estado.revision_aparte }) }),
    ...(agente?.antes ? { agente_antes: agente.antes } : {}),
    ...(tutor?.antes ? { tutor_antes: tutor.antes } : {}),
  };
  return Object.keys(pedido).length ? pedido : null;
}

function versionDe(prueba: unknown): number | null {
  if (prueba && typeof prueba === "object" && "version" in prueba) {
    const version = Number((prueba as { version: unknown }).version);
    return Number.isFinite(version) ? version : null;
  }
  return null;
}
