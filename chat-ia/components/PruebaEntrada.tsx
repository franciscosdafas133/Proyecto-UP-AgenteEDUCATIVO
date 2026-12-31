"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useReducer, useRef, useState, type FormEvent, type ReactNode } from "react";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import {
  faltantes, MAX_PARRAFO, MAX_TEXTO, NUMERO, sinResponder, validarEncuesta, validarRespuestas,
  type EnCurso, type EncuestaAbierta, type Opcion, type Pregunta, type PreguntaEncuesta, type Respuestas, type Vista,
} from "@/lib/prueba-entrada";
import { Guardador, pedirPrueba, type Entrega, type EstadoGuardado, type Respondido } from "@/lib/prueba-entrada-guardado";
import "./prueba-entrada.css";

const SIN_CONEXION = "No pudimos conectar. Revisa tu internet e inténtalo otra vez.";
const SIN_SERVIDOR = "EDÜKA no respondió. No es tu internet: espera un momento e inténtalo otra vez.";
const SIN_SESION = "Tu sesión se cerró. Entra otra vez y vuelve a esta dirección.";
const ESTADOS = ["cerrada", "fuera_de_lista", "codigo", "en_curso", "encuesta", "terminada"];
/** Lo que dice la ruta y, apenas se entrega la prueba, «entregada». */
type EnPantalla = Vista | { estado: "entregada"; momento: string };

function problemaDe(res: Respondido) {
  if (res.tipo === "sesion") return SIN_SESION;
  if (res.tipo === "ok") return typeof res.cuerpo.error === "string" ? res.cuerpo.error : SIN_SERVIDOR;
  return res.servidor ? SIN_SERVIDOR : SIN_CONEXION;
}

function vistaDe(res: Respondido): Vista | null {
  return res.tipo === "ok" && res.estado === 200 && ESTADOS.includes(String(res.cuerpo.estado)) ? res.cuerpo as Vista : null;
}

export default function PruebaEntrada() {
  const [vista, setVista] = useState<EnPantalla | null>(null);
  const [problema, setProblema] = useState<Respondido | null>(null);
  // Cada carga monta la prueba de nuevo, con lo que tenga el servidor.
  const [carga, setCarga] = useState(0);
  // Tocó «Responder la encuesta».
  const [empezo, setEmpezo] = useState(false);

  const recibir = useCallback((nueva: EnPantalla) => {
    setVista(nueva);
    setCarga((n) => n + 1);
  }, []);
  const cargar = useCallback(async () => {
    setProblema(null);
    setVista(null);
    const res = await pedirPrueba();
    const nueva = vistaDe(res);
    if (nueva) recibir(nueva);
    else setProblema(res);
  }, [recibir]);
  useEffect(() => { void cargar(); }, [cargar]);

  // Quien ya respondió algo vuelve directo a donde quedó.
  const porEmpezar = vista?.estado === "entregada"
    || (vista?.estado === "encuesta" && !empezo && vista.posicion === 0 && Object.keys(vista.respuestas).length === 0);
  const momento = vista && "momento" in vista ? vista.momento : null;
  if (vista?.estado === "en_curso") {
    return (
      <Examen
        key={carga} prueba={vista} alRecargar={cargar}
        alEntregar={() => recibir({ estado: "entregada", momento: vista.momento })}
      />
    );
  }
  if (vista?.estado === "encuesta" && !porEmpezar) {
    return (
      <Encuesta
        key={carga} abierta={vista} alRecargar={cargar}
        alEntregar={() => recibir({ estado: "terminada", momento: vista.momento })}
      />
    );
  }
  return (
    <Marco momento={momento}>
      {!vista && !problema && <p role="status" className="prueba-tarjeta">Abriendo la prueba…</p>}
      {problema && (
        <Tarjeta titulo={problema.tipo === "sesion" ? "Tu sesión se cerró" : "No pudimos abrir la prueba"}>
          <p role="alert">{problema.tipo === "sesion" ? "Entra otra vez y vuelve a esta dirección. Lo que avanzaste está guardado." : problemaDe(problema)}</p>
          {problema.tipo === "sesion"
            ? <a className="prueba-btn principal" href="/login">Entrar</a>
            : <button type="button" className="prueba-btn principal" onClick={cargar}>Intentar otra vez</button>}
        </Tarjeta>
      )}
      {vista?.estado === "cerrada" && (
        <Tarjeta titulo="La prueba no está abierta">
          <p>{vista.guardada && "Lo que avanzaste quedó guardado. "}Vuelve cuando tu docente lo indique.</p>
          <button type="button" className="prueba-btn" onClick={cargar}>Revisar otra vez</button>
        </Tarjeta>
      )}
      {vista?.estado === "fuera_de_lista" && (
        <Tarjeta titulo="Tu correo no está en la lista de la clase" enfocar>
          <p>Avisa a tu docente. Entraste con <strong>{vista.correo}</strong>.</p>
          <button type="button" className="prueba-btn principal" onClick={cargar}>Revisar otra vez</button>
        </Tarjeta>
      )}
      {vista?.estado === "codigo" && <Codigo alEntrar={recibir} />}
      {porEmpezar && <Invitacion alEmpezar={(encuesta) => { setEmpezo(true); recibir(encuesta); }} />}
      {vista?.estado === "terminada" && (
        <Tarjeta titulo="Recibimos tu prueba. Gracias" enfocar>
          <p>Ya terminaste. No tienes que hacer nada más.</p>
          <Link className="prueba-btn principal" href="/">Ir a EDÜKA</Link>
        </Tarjeta>
      )}
    </Marco>
  );
}

function Marco({ momento, estado, children }: { momento: string | null; estado?: ReactNode; children: ReactNode }) {
  return (
    <main className="prueba">
      <header className="prueba-cab">
        <div className="prueba-cab-dentro">
          <AvatarEduka className="h-10 w-10 shrink-0" />
          <div className="min-w-0">
            <NombreEduka className="h-3.5" />
            <h1>{momento ? `Prueba de ${momento}` : "Prueba"}</h1>
          </div>
          {estado}
        </div>
      </header>
      <div className="prueba-cuerpo">{children}</div>
    </main>
  );
}

export function Tarjeta({ titulo, kicker, enfocar = false, children }: { titulo: string; kicker?: string; enfocar?: boolean; children: ReactNode }) {
  const encabezado = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if (enfocar) encabezado.current?.focus(); }, [enfocar]);
  return (
    <section className="prueba-tarjeta">
      {kicker && <p className="prueba-kicker">{kicker}</p>}
      <h2 ref={encabezado} tabIndex={-1}>{titulo}</h2>
      {children}
    </section>
  );
}

function Codigo({ alEntrar }: { alEntrar: (vista: Vista) => void }) {
  const [codigo, setCodigo] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const entrar = async (evento: FormEvent) => {
    evento.preventDefault();
    if (enviando) return;
    setEnviando(true);
    setError("");
    const res = await pedirPrueba({ accion: "entrar", codigo });
    const vista = vistaDe(res);
    if (vista) return alEntrar(vista);
    setEnviando(false);
    setError(problemaDe(res));
  };

  return (
    <Tarjeta titulo="Escribe el código del aula">
      <form onSubmit={entrar} className="prueba-form">
        <label htmlFor="codigo">Te lo da tu docente al empezar la clase.</label>
        <input
          id="codigo" type="text" required autoFocus maxLength={60} value={codigo} onChange={(e) => setCodigo(e.target.value)}
          autoComplete="off" autoCapitalize="characters" autoCorrect="off" spellCheck={false}
          aria-invalid={error !== ""} aria-describedby={error ? "codigo-error" : undefined}
        />
        {error && <p id="codigo-error" role="alert" className="prueba-error">{error}</p>}
        <button type="submit" className="prueba-btn principal" disabled={enviando} aria-busy={enviando}>
          {enviando ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </Tarjeta>
  );
}

/** La prueba ya se entregó. Sigue la encuesta, que se puede retomar después. */
function Invitacion({ alEmpezar }: { alEmpezar: (vista: Vista) => void }) {
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const empezar = async () => {
    if (enviando) return;
    setEnviando(true);
    setError("");
    const res = await pedirPrueba();
    const vista = vistaDe(res);
    if (vista) return alEmpezar(vista);
    setEnviando(false);
    setError(problemaDe(res));
  };

  return (
    <>
      <Tarjeta titulo="Recibimos tu prueba. Gracias" enfocar><p>Queda una encuesta corta, aparte de la prueba.</p></Tarjeta>
      <Tarjeta kicker="Encuesta" titulo="Tus hábitos de estudio">
        <p>Toma unos 7 minutos. Pregunta cómo estudias, y también por tu descanso y los nervios en los exámenes. La lee solo el equipo de EDÜKA.</p>
        <p>Si tienes que salir, vuelve hoy a esta misma dirección y sigue donde quedaste.</p>
        {error && <p role="alert" className="prueba-error">{error}</p>}
        <div className="prueba-acciones">
          <button type="button" className="prueba-btn principal" onClick={empezar} disabled={enviando}>Responder la encuesta</button>
        </div>
      </Tarjeta>
    </>
  );
}

const TEXTO_ESTADO: Record<EstadoGuardado, string> = {
  guardado: "Guardado", pendiente: "Sin guardar", guardando: "Guardando…",
  fallo: "Sin guardar", sesion: "Sin guardar", conflicto: "Sin guardar",
};

/** Lo que comparten la prueba y la encuesta: guardar solo, avisar al salir y pasar de pantalla. */
function useGuardador<R>(crear: (pintar: () => void) => Guardador<R>) {
  const [, pintar] = useReducer((n: number) => n + 1, 0);
  const [guardador] = useState(() => crear(pintar));

  useEffect(() => {
    guardador.abrir();
    const volver = () => void guardador.guardar();
    const irse = () => void guardador.guardar(true);
    const visible = () => (document.visibilityState === "hidden" ? irse() : volver());
    const avisar = (evento: BeforeUnloadEvent) => { if (guardador.sinGuardar) evento.preventDefault(); };
    window.addEventListener("online", volver);
    window.addEventListener("focus", volver);
    window.addEventListener("pagehide", irse);
    window.addEventListener("beforeunload", avisar);
    document.addEventListener("visibilitychange", visible);
    return () => {
      guardador.cerrar();
      window.removeEventListener("online", volver);
      window.removeEventListener("focus", volver);
      window.removeEventListener("pagehide", irse);
      window.removeEventListener("beforeunload", avisar);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [guardador]);

  const cambiar = (respuestas: R) => {
    guardador.cambiar(respuestas);
    pintar();
  };
  const ir = (destino: number) => {
    guardador.cambiar(guardador.respuestas, destino);
    void guardador.guardar();
    pintar();
    window.scrollTo(0, 0);
  };
  return { guardador, cambiar, ir };
}

function Pantalla<R>({ guardador, momento, paso, ultimo, avance, empezar, volver, ir, alRecargar, children }: {
  guardador: Guardador<R>; momento: string; paso: number; ultimo: number; avance: number; empezar?: string; volver?: boolean;
  ir: (destino: number) => void; alRecargar: () => void; children: ReactNode;
}) {
  const { estado } = guardador;
  return (
    <Marco momento={momento} estado={<p className="prueba-estado" data-estado={estado}>{TEXTO_ESTADO[estado]}</p>}>
      <Avisos estado={estado} reintentar={() => void guardador.guardar()} />
      {estado === "conflicto" ? (
        <Tarjeta titulo="Seguiste en otra pestaña o equipo" enfocar>
          <p>Allá se guardó algo más nuevo. Si lo usas, lo que escribiste aquí no se borra: podrás volver a verlo. Si sigues con lo de aquí, reemplaza a lo de allá.</p>
          <div className="prueba-acciones">
            <button type="button" className="prueba-btn principal" onClick={() => { guardador.dejarAparte(); alRecargar(); }}>
              Usar lo guardado allá
            </button>
            <button type="button" className="prueba-btn" onClick={() => guardador.seguirConEsto()}>Usar lo que tengo aquí</button>
          </div>
        </Tarjeta>
      ) : (
        <>
          {guardador.aparte && (
            <div className="prueba-aviso">
              <p>Hay dos versiones: la que ves y otra que quedó aparte en este equipo. Se entrega la que ves.</p>
              <div className="prueba-acciones">
                <button type="button" className="prueba-btn" onClick={() => guardador.traerAparte()}>Cambiar a la otra versión</button>
              </div>
            </div>
          )}
          <div className="prueba-barra" aria-hidden><span style={{ width: `${avance * 100}%` }} /></div>
          {children}
          <nav className="prueba-acciones entre" aria-label="Avanzar">
            {paso > 0 && <button type="button" className="prueba-btn" onClick={() => ir(paso - 1)}>Anterior</button>}
            {paso < ultimo && (
              <button type="button" className="prueba-btn principal" onClick={() => ir(volver ? ultimo : paso + 1)}>
                {volver ? "Volver a la entrega" : (paso === 0 && empezar) || "Siguiente"}
              </button>
            )}
          </nav>
        </>
      )}
    </Marco>
  );
}

/** Copia del registro con ese valor; sin valor, la respuesta queda en blanco. */
function con<T>(registro: Record<string, T>, id: string, valor: T | undefined) {
  const nuevo = { ...registro };
  if (valor === undefined) delete nuevo[id];
  else nuevo[id] = valor;
  return nuevo;
}

function Examen({ prueba, alRecargar, alEntregar }: { prueba: EnCurso; alRecargar: () => void; alEntregar: () => void }) {
  const { forma } = prueba;
  const { guardador, cambiar, ir } = useGuardador<Respuestas>((pintar) =>
    new Guardador("prueba", prueba, (crudo) => validarRespuestas(forma, crudo), pintar, alEntregar));
  const pasoParrafo = forma.preguntas.length + 1;
  const pasoEntrega = pasoParrafo + 1;
  const paso = Math.min(guardador.posicion, pasoEntrega);
  const { respuestas } = guardador;
  const pregunta = paso >= 1 && paso < pasoParrafo ? forma.preguntas[paso - 1] : null;
  const faltan = faltantes(forma, respuestas);
  // Quien va a completar algo desde la entrega vuelve a ella con un toque.
  const [volver, setVolver] = useState(false);
  const completar = (destino: number) => { setVolver(true); ir(destino); };

  return (
    <Pantalla
      guardador={guardador} momento={prueba.momento} paso={paso} ultimo={pasoEntrega} avance={paso / pasoEntrega} empezar="Empezar"
      ir={(destino) => { setVolver(false); ir(destino); }} volver={volver} alRecargar={alRecargar}
    >
      {paso === 0 && (
        <Tarjeta key={paso} titulo="Instrucciones" enfocar>
          <p className="prueba-texto">{forma.instrucciones}</p>
          <p className="prueba-nota">Lo que avanzas se guarda solo. Puedes volver atrás hasta que entregues.</p>
        </Tarjeta>
      )}
      {pregunta && (
        <Tarjeta key={paso} kicker={`Pregunta ${paso} de ${forma.preguntas.length}`} titulo={pregunta.consigna} enfocar>
          <Responder
            pregunta={pregunta} valor={respuestas.preguntas[pregunta.id]}
            cambiar={(valor) => cambiar({ ...guardador.respuestas, preguntas: con(guardador.respuestas.preguntas, pregunta.id, valor) })}
          />
        </Tarjeta>
      )}
      {paso === pasoParrafo && (
        <Tarjeta key={paso} kicker="Párrafo" titulo={forma.parrafo.consigna} enfocar>
          <CajaTexto
            etiqueta="Corrige aquí mismo" maximo={MAX_PARRAFO} valor={respuestas.parrafo ?? forma.parrafo.texto}
            cambiar={(parrafo) => cambiar({ ...guardador.respuestas, parrafo })}
          />
          <details className="prueba-original">
            <summary>Ver el párrafo original</summary>
            <p className="prueba-texto">{forma.parrafo.texto}</p>
          </details>
        </Tarjeta>
      )}
      {paso === pasoEntrega && (
        <Entregar key={paso} parte="prueba" falta={faltan.length > 0} entregar={() => guardador.entregar()}>
          {faltan.length === 0 ? <p>Respondiste todo.</p> : (
            <>
              <p>Te falta:</p>
              <ul className="prueba-faltan">
                {forma.preguntas.map((p, i) => faltan.includes(p.id) && (
                  <li key={p.id}><button type="button" className="prueba-btn" onClick={() => completar(i + 1)}>Pregunta {i + 1}</button></li>
                ))}
                {faltan.includes(forma.parrafo.id) && (
                  <li><button type="button" className="prueba-btn" onClick={() => completar(pasoParrafo)}>Párrafo sin corregir</button></li>
                )}
              </ul>
            </>
          )}
        </Entregar>
      )}
    </Pantalla>
  );
}

function Encuesta({ abierta, alRecargar, alEntregar }: { abierta: EncuestaAbierta; alRecargar: () => void; alEntregar: () => void }) {
  const { encuesta } = abierta;
  const { guardador, cambiar, ir } = useGuardador((pintar) =>
    new Guardador("encuesta", abierta, (crudo) => validarEncuesta(encuesta, crudo), pintar, alEntregar));
  // La pregunta sin responder a la que se lleva. Mientras haya una, se marcan todas las que faltan en su parte.
  const [foco, setFoco] = useState<{ id: string } | null>(null);
  useEffect(() => { if (foco) document.getElementById(`habito-${foco.id}`)?.focus(); }, [foco]);
  const partes = [...new Set(encuesta.map((p) => p.parte))];
  const paso = Math.min(guardador.posicion, partes.length);
  const { respuestas } = guardador;
  const faltan = sinResponder(encuesta, respuestas);
  const primera = encuesta.find((p) => faltan.includes(p.id));
  const cuantas = faltan.length === 1 ? "1 pregunta" : `${faltan.length} preguntas`;
  const pasar = (destino: number) => {
    const pendiente = encuesta.find((p) => p.parte === partes[paso] && faltan.includes(p.id));
    if (destino > paso && pendiente) return setFoco({ id: pendiente.id });
    setFoco(null);
    ir(destino);
  };

  return (
    <Pantalla
      guardador={guardador} momento={abierta.momento} paso={paso} ultimo={partes.length} avance={(paso + 1) / (partes.length + 1)}
      ir={pasar} alRecargar={alRecargar}
    >
      {paso < partes.length ? (
        <Tarjeta key={paso} kicker={`Encuesta · Parte ${paso + 1} de ${partes.length}`} titulo={partes[paso]} enfocar={!foco}>
          {encuesta.filter((p) => p.parte === partes[paso]).map((p) => (
            <Habito
              key={p.id} pregunta={p} valor={respuestas[p.id]} falta={foco !== null && faltan.includes(p.id)}
              cambiar={(valor) => cambiar(con(guardador.respuestas, p.id, valor))}
            />
          ))}
        </Tarjeta>
      ) : (
        <Entregar
          key={paso} parte="encuesta" falta={faltan.length > 0}
          entregar={() => guardador.entregar()}
        >
          {!primera ? <p>Respondiste todo.</p> : (
            <>
              <p>Te {faltan.length === 1 ? "falta" : "faltan"} {cuantas}.</p>
              <button type="button" className="prueba-btn" onClick={() => { ir(partes.indexOf(primera.parte)); setFoco({ id: primera.id }); }}>
                Ir a la primera sin responder
              </button>
            </>
          )}
        </Entregar>
      )}
    </Pantalla>
  );
}

/** Qué pasa cuando no se guarda. Al lector de pantalla solo se le avisa el problema y cuándo se resolvió. */
function Avisos({ estado, reintentar }: { estado: EstadoGuardado; reintentar: () => void }) {
  const [hubo, setHubo] = useState(false);
  const mal = estado === "fallo" || estado === "sesion";
  useEffect(() => { if (mal) setHubo(true); }, [mal]);
  return (
    <>
      <p role="status" className="sr-only">{hubo && estado === "guardado" ? "Ya se guardó todo." : ""}</p>
      {mal && (
        <div role="alert" className="prueba-aviso">
          <p>
            {estado === "sesion"
              ? "Tu sesión se cerró. Lo que escribiste sigue aquí, pero todavía no se guarda. Entra otra vez en una pestaña nueva y vuelve a esta."
              : "No pudimos guardar lo último. Está solo en este equipo y lo seguimos intentando. No cierres esta página."}
          </p>
          <div className="prueba-acciones">
            {estado === "sesion" && <a className="prueba-btn" href="/login" target="_blank" rel="noopener">Entrar en otra pestaña</a>}
            <button type="button" className="prueba-btn" onClick={reintentar}>{estado === "sesion" ? "Ya entré" : "Guardar ahora"}</button>
          </div>
        </div>
      )}
    </>
  );
}

// Sin corrector del navegador: subrayaría las faltas que la prueba quiere medir. La caja crece con lo escrito (el texto
// va también en data-texto, que le da el alto en el CSS): con una parte escondida habría errores que nadie ve.
export function CajaTexto({ etiqueta, valor, maximo, cambiar }: {
  etiqueta: string; valor: string; maximo: number; cambiar: (valor: string) => void;
}) {
  const id = useId();
  return (
    <div className="prueba-campo">
      <label htmlFor={id}>{etiqueta}</label>
      <div className="prueba-crece" data-texto={valor}>
        <textarea
          id={id} lang="es" rows={4} maxLength={maximo} value={valor} onChange={(e) => cambiar(e.target.value)}
          spellCheck={false} autoCorrect="off" autoCapitalize="off" autoComplete="off" data-gramm="false"
        />
      </div>
    </div>
  );
}

/** Con `numeros` se ve solo el número de cada grado; el lector de pantalla dice el texto completo. */
function Opciones({ nombre, tipo, opciones, elegidas, numeros = false, cambiar }: {
  nombre: string; tipo: "radio" | "checkbox"; opciones: Opcion[]; elegidas: string[]; numeros?: boolean;
  cambiar: (id: string, marcada: boolean) => void;
}) {
  return opciones.map((o, i) => (
    <label key={o.id} className={numeros ? "prueba-opcion prueba-grado" : "prueba-opcion"}>
      <input
        type={tipo} name={nombre} checked={elegidas.includes(o.id)} aria-label={numeros ? o.texto : undefined}
        onChange={(e) => cambiar(o.id, e.target.checked)}
      />
      <span>{numeros ? i + 1 : o.texto}</span>
    </label>
  ));
}

export function Responder({ pregunta, valor, cambiar }: {
  pregunta: Pregunta; valor: string | undefined; cambiar: (valor: string) => void;
}) {
  return (
    <>
      {pregunta.texto && <blockquote className="prueba-texto prueba-cita">{pregunta.texto}</blockquote>}
      {pregunta.tipo === "texto" ? (
        <CajaTexto etiqueta="Tu respuesta" maximo={MAX_TEXTO} valor={valor ?? ""} cambiar={cambiar} />
      ) : (
        <fieldset className="prueba-opciones">
          <legend className="sr-only">{pregunta.consigna}</legend>
          <Opciones
            nombre={pregunta.id} tipo="radio" opciones={pregunta.opciones ?? []} elegidas={valor ? [valor] : []} cambiar={cambiar}
          />
        </fieldset>
      )}
    </>
  );
}

type PropsHabito = {
  pregunta: PreguntaEncuesta; valor: string | string[] | undefined; falta: boolean; cambiar: (valor: string | string[] | undefined) => void;
};

export function Habito({ pregunta, valor, falta, cambiar }: PropsHabito) {
  const consigna = <>{pregunta.consigna}{falta && <span className="prueba-error"> Falta responder.</span>}</>;
  if (pregunta.tipo === "numero") return <Numero pregunta={pregunta} valor={valor} falta={falta} cambiar={cambiar} consigna={consigna} />;
  const opciones = pregunta.opciones ?? [];
  const elegidas = Array.isArray(valor) ? valor : valor ? [valor] : [];
  const varias = pregunta.tipo === "varias";
  const comunes = {
    nombre: pregunta.id, elegidas,
    cambiar: (id: string, marcada: boolean) => {
      if (!varias) return cambiar(id);
      const sola = (x: string) => opciones.find((o) => o.id === x)?.sola;
      const otras = elegidas.filter((x) => x !== id && !(marcada && (sola(id) || sola(x))));
      const nuevas = marcada ? [...otras, id] : otras;
      cambiar(nuevas.length > 0 ? nuevas : undefined);
    },
  };
  return (
    <fieldset id={`habito-${pregunta.id}`} tabIndex={-1} className="prueba-opciones prueba-habito">
      <legend>{consigna}{varias && <span className="prueba-nota"> Puedes marcar varias.</span>}</legend>
      {pregunta.tipo === "escala" ? (
        <>
          <div className="prueba-escala"><Opciones {...comunes} tipo="radio" opciones={opciones.slice(0, 5)} numeros /></div>
          <p className="prueba-extremos" aria-hidden><span>{opciones[0]?.texto}</span><span>{opciones[4]?.texto}</span></p>
          <Opciones {...comunes} tipo="radio" opciones={opciones.slice(5)} />
        </>
      ) : (
        <Opciones {...comunes} tipo={varias ? "checkbox" : "radio"} opciones={opciones} />
      )}
    </fieldset>
  );
}

function Numero({ pregunta, valor, falta, cambiar, consigna }: PropsHabito & { consigna: ReactNode }) {
  const id = `habito-${pregunta.id}`;
  const [escrito, setEscrito] = useState(typeof valor === "string" ? valor : "");
  const mal = escrito !== "" && !NUMERO.test(escrito);
  return (
    <div className="prueba-campo prueba-habito">
      <label htmlFor={id}>{consigna}</label>
      <input
        id={id} type="text" inputMode="numeric" autoComplete="off" className="corto" value={escrito}
        aria-invalid={mal || falta} aria-describedby={mal ? `${id}-error` : undefined}
        onChange={(e) => {
          const nuevo = e.target.value.trim();
          setEscrito(nuevo);
          cambiar(NUMERO.test(nuevo) ? nuevo : undefined);
        }}
      />
      {mal && <p id={`${id}-error`} role="alert" className="prueba-error">Escribe un número entero del 0 al 20. Así como está no se guarda.</p>}
    </div>
  );
}

function Entregar({ parte, falta, entregar, children }: {
  parte: "prueba" | "encuesta"; falta: boolean; entregar: () => Promise<Entrega>; children: ReactNode;
}) {
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState<Entrega | null>(null);
  const dialogo = useRef<HTMLDialogElement>(null);
  const pregunta = useRef<HTMLParagraphElement>(null);
  const errores: Partial<Record<Entrega, string>> = {
    fallo: "No pudimos confirmar tu entrega: no la des por hecha. Lo que escribiste sigue aquí. Inténtalo otra vez.",
    sesion: `Tu ${parte} todavía no está entregada: tu sesión se cerró. Entra en otra pestaña, vuelve a esta e inténtalo otra vez.`,
    faltan: `Tu ${parte} todavía no está entregada: falta responder algo. Recarga la página para verlo.`,
  };
  const error = resultado && errores[resultado];

  const confirmar = () => {
    setResultado(null);
    // Un diálogo del navegador: retiene el foco, se cierra con Escape y devuelve el foco al botón.
    dialogo.current?.showModal();
    pregunta.current?.focus();
  };
  const enviar = async () => {
    if (enviando) return;
    setEnviando(true);
    setResultado(null);
    setResultado(await entregar());
    setEnviando(false);
  };

  return (
    <Tarjeta kicker="Último paso" titulo={parte === "prueba" ? "Entrega tu prueba" : "Entrega la encuesta"} enfocar>
      {children}
      {falta ? (
        <p className="prueba-nota">Podrás entregar cuando respondas todo.</p>
      ) : (
        <button type="button" className="prueba-btn principal" onClick={confirmar}>Entregar</button>
      )}
      <dialog
        ref={dialogo} role="alertdialog" aria-labelledby="entregar-pregunta" className="prueba-confirmar"
        onCancel={(e) => { if (enviando) e.preventDefault(); }}
      >
        <p id="entregar-pregunta" ref={pregunta} tabIndex={-1}>
          <strong>¿Entregas ahora?</strong> Después no podrás cambiar nada.
        </p>
        {error && <p role="alert" className="prueba-error">{error}</p>}
        <div className="prueba-acciones">
          <button type="button" className="prueba-btn principal" onClick={enviar} disabled={enviando} aria-busy={enviando}>
            {enviando ? "Entregando…" : error ? "Intentar otra vez" : "Sí, entregar"}
          </button>
          {resultado === "sesion" && <a className="prueba-btn" href="/login" target="_blank" rel="noopener">Entrar en otra pestaña</a>}
          <button type="button" className="prueba-btn" onClick={() => dialogo.current?.close()} disabled={enviando}>Seguir revisando</button>
        </div>
      </dialog>
    </Tarjeta>
  );
}
