"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { guardarMarca } from "@/app/docente/prueba/acciones";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import { CajaTexto, Habito, Responder, Tarjeta } from "@/components/PruebaEntrada";
import { MAX_PARRAFO } from "@/lib/prueba-entrada";
import {
  claveDe, MARCA_VACIA, MAX_COMENTARIO, revisada,
  type ContenidoPrueba, type FormaRevision, type Marca, type Parte, type Revision, type Veredicto,
} from "@/lib/prueba-revision";
import "../prueba-entrada.css";

export type Seccion = "inicio" | "A" | "B" | "encuesta" | "consultas" | "enviar";
type Estado = "guardado" | "guardando" | "fallo";
type Guardar = (parte: Parte, item: string, marca: Marca) => void;

const TEMAS: Record<string, string> = {
  estructura: "Estructura del párrafo", sustantivo: "Sustantivo", adjetivo: "Adjetivo", articulo: "Artículo",
  adverbio: "Adverbio", pronombres: "Pronombres", verbo: "Verbo", verboides: "Verboides", oracion: "Oración",
  sujeto: "Sujeto", objetos: "Objetos (predicado)", "voz-pasiva": "Voz pasiva", acentuacion: "Tildes",
  coma: "Coma", letras: "Ortografía de letras", nexos: "Nexos",
};

/** Las pantallas de una versión, en el orden en que las ve el alumno. */
function pantallasDe(forma: FormaRevision) {
  return ["instrucciones", ...forma.preguntas.map((p) => p.id), "parrafo"];
}

export default function RevisarPrueba({ contenido, revision, sinGuardar, abrirEn, soloMirar = false }: {
  contenido: ContenidoPrueba | null; revision: Revision; sinGuardar: boolean;
  /** El equipo la mira igual que la docente, pero lo que marca no se guarda. */
  soloMirar?: boolean;
  /** Dónde abre (por omisión, el inicio). Sirve para las capturas de prueba. */
  abrirEn?: { seccion: Seccion; paso?: number };
}) {
  const [seccion, setSeccion] = useState<Seccion>(abrirEn?.seccion ?? "inicio");
  const [marcas, setMarcas] = useState<Revision>(revision);
  const [estados, setEstados] = useState<Record<string, Estado>>({});
  const [error, setError] = useState(sinGuardar ? "Su revisión no se pudo cargar: lo que marque puede no guardarse." : "");

  const guardar: Guardar = (parte, item, marca) => {
    const clave = claveDe(parte, item);
    setMarcas((m) => ({ ...m, [clave]: marca }));
    if (soloMirar) return;
    setEstados((e) => ({ ...e, [clave]: "guardando" }));
    void guardarMarca(parte, item, marca).then((r) => {
      setEstados((e) => ({ ...e, [clave]: r.ok ? "guardado" : "fallo" }));
      setError(r.ok ? "" : r.mensaje ?? "No se guardó.");
    });
  };

  if (!contenido) {
    return (
      <Cascaron seccion={seccion} ir={setSeccion} sinMenu soloMirar={soloMirar}>
        <Tarjeta titulo="La prueba todavía no está lista para revisar">
          <p>Avise al equipo de EDÜKA: falta subir las preguntas.</p>
        </Tarjeta>
      </Cascaron>
    );
  }
  const cuenta = (parte: Parte, items: string[]) => items.filter((i) => revisada(parte, marcas[claveDe(parte, i)])).length;
  const partesEncuesta = [...new Set(contenido.encuesta.preguntas.map((p) => p.parte))];
  const progreso = {
    A: [cuenta("A", pantallasDe(contenido.formas.A)), pantallasDe(contenido.formas.A).length],
    B: [cuenta("B", pantallasDe(contenido.formas.B)), pantallasDe(contenido.formas.B).length],
    encuesta: [cuenta("encuesta", partesEncuesta.map((_, i) => `parte-${i + 1}`)), partesEncuesta.length],
    consultas: [cuenta("consultas", contenido.consultas.map((c) => c.id)), contenido.consultas.length],
  } as const;
  const enviada = marcas[claveDe("general", "envio")]?.contenido === "si";

  return (
    <Cascaron seccion={seccion} ir={setSeccion} progreso={progreso} soloMirar={soloMirar}>
      {soloMirar && <p role="note" className="prueba-aviso"><b>Vista del equipo.</b> Así la ve la docente. Lo que marque aquí no se guarda.</p>}
      {error && <p role="alert" className="prueba-aviso">{error}</p>}
      {seccion === "inicio" && <Inicio progreso={progreso} enviada={enviada} ir={setSeccion} />}
      {(seccion === "A" || seccion === "B") && (
        <Version key={seccion} letra={seccion} forma={contenido.formas[seccion]} marcas={marcas} estados={estados} guardar={guardar} pasoInicial={abrirEn?.paso} />
      )}
      {seccion === "encuesta" && (
        <EncuestaRevision preguntas={contenido.encuesta.preguntas} partes={partesEncuesta} marcas={marcas} estados={estados} guardar={guardar} />
      )}
      {seccion === "consultas" && (
        <Tarjeta kicker="Consultas" titulo="Cinco decisiones que necesitamos de usted">
          <p className="prueba-nota">Lea nuestra propuesta y escriba su respuesta. Si está de acuerdo, basta con marcarlo.</p>
          {contenido.consultas.map((c, i) => (
            <Consulta key={c.id} numero={i + 1} consulta={c} marca={marcas[claveDe("consultas", c.id)]} estado={estados[claveDe("consultas", c.id)]} guardar={guardar} />
          ))}
          <div className="prueba-acciones"><button type="button" className="prueba-btn principal" onClick={() => setSeccion("enviar")}>Ir a enviar</button></div>
        </Tarjeta>
      )}
      {seccion === "enviar" && <Enviar progreso={progreso} marca={marcas[claveDe("general", "envio")]} estado={estados[claveDe("general", "envio")]} guardar={guardar} />}
    </Cascaron>
  );
}

type Progreso = Record<"A" | "B" | "encuesta" | "consultas", readonly [number, number]>;
const MENU: [Seccion, string][] = [["inicio", "Inicio"], ["A", "Versión A"], ["B", "Versión B"], ["encuesta", "Encuesta"], ["consultas", "Consultas"], ["enviar", "Enviar"]];

function Cascaron({ seccion, ir, progreso, sinMenu = false, soloMirar = false, children }: {
  seccion: Seccion; ir: (s: Seccion) => void; progreso?: Progreso; sinMenu?: boolean; soloMirar?: boolean; children: ReactNode;
}) {
  return (
    <main className="prueba revision">
      <header className="prueba-cab">
        <div className="prueba-cab-dentro revision-ancho">
          <AvatarEduka className="h-10 w-10 shrink-0" />
          <div className="min-w-0">
            <NombreEduka className="h-3.5" />
            <h1>Revisión de la prueba de entrada</h1>
          </div>
          <Link href={soloMirar ? "/desarrollador/docente" : "/docente"} className="prueba-btn revision-volver">{soloMirar ? "Volver a la sala" : "Volver a mi sala"}</Link>
        </div>
        {!sinMenu && (
          <nav className="revision-menu revision-ancho" aria-label="Partes de la revisión">
            {MENU.map(([id, nombre]) => {
              const p = progreso && id in progreso ? progreso[id as keyof Progreso] : null;
              return (
                <button key={id} type="button" aria-current={seccion === id ? "page" : undefined} onClick={() => { ir(id); window.scrollTo(0, 0); }}>
                  {nombre}{p && <span className="revision-cuenta" data-completa={p[0] === p[1] || undefined}>{p[0]}/{p[1]}</span>}
                </button>
              );
            })}
          </nav>
        )}
      </header>
      <div className="prueba-cuerpo revision-ancho">{children}</div>
    </main>
  );
}

function Inicio({ progreso, enviada, ir }: { progreso: Progreso; enviada: boolean; ir: (s: Seccion) => void }) {
  return (
    <>
      <Tarjeta titulo="Así verán la prueba sus alumnos" enfocar>
        <p>Antes de abrirla a sus alumnos, le pedimos revisarla. Verá cada pantalla <strong>igual que la verá el alumno</strong>, con su diseño, y al lado, un espacio para su opinión.</p>
        <ol className="revision-pasos">
          <li><strong>Elija la versión A o la B</strong> en el menú de arriba. Miden lo mismo con oraciones distintas: la mitad del salón da la A y la otra mitad, la B. Así no se copian.</li>
          <li><strong>Avance como un alumno.</strong> Puede responder para probar: aquí no se guarda nada como alumno.</li>
          <li><strong>En cada pantalla, marque</strong> si el contenido está bien (Sí, Cambiar o Quitar) y si el diseño se entiende. Con «Ver respuesta» verá la clave y el porqué.</li>
          <li><strong>Revise la encuesta</strong> y responda las <strong>consultas</strong>. Al final, <strong>envíe su revisión</strong>.</li>
        </ol>
        <p className="prueba-nota">Lo que marca se guarda solo. Puede salir y seguir otro día. Si cambia o quita una pregunta en una versión, haremos lo mismo con su pareja en la otra.</p>
        <div className="prueba-acciones">
          <button type="button" className="prueba-btn principal" onClick={() => ir("A")}>Empezar con la versión A</button>
          <button type="button" className="prueba-btn" onClick={() => ir("B")}>Ver la versión B</button>
        </div>
      </Tarjeta>
      <Tarjeta kicker="Su avance" titulo={enviada ? "Revisión enviada. Gracias" : "Pantallas revisadas"}>
        <ul className="revision-avance">
          <li><span>Versión A</span><b>{progreso.A[0]} de {progreso.A[1]}</b></li>
          <li><span>Versión B</span><b>{progreso.B[0]} de {progreso.B[1]}</b></li>
          <li><span>Encuesta</span><b>{progreso.encuesta[0]} de {progreso.encuesta[1]}</b></li>
          <li><span>Consultas</span><b>{progreso.consultas[0]} de {progreso.consultas[1]}</b></li>
        </ul>
      </Tarjeta>
    </>
  );
}

function Version({ letra, forma, marcas, estados, guardar, pasoInicial = 0 }: {
  letra: "A" | "B"; forma: FormaRevision; marcas: Revision; estados: Record<string, Estado>; guardar: Guardar; pasoInicial?: number;
}) {
  const pantallas = pantallasDe(forma);
  const [paso, setPaso] = useState(pasoInicial);
  const [respuestas, setRespuestas] = useState<Record<string, string>>({});
  const [parrafo, setParrafo] = useState<string | null>(null);
  const item = pantallas[paso];
  const pregunta = forma.preguntas.find((p) => p.id === item);
  const ir = (n: number) => { setPaso(n); window.scrollTo(0, 0); };

  let vista: ReactNode;
  let clave: ReactNode = null;
  if (item === "instrucciones") {
    vista = (
      <Tarjeta key={item} titulo="Instrucciones">
        <p className="prueba-texto">{forma.instrucciones}</p>
        <p className="prueba-nota">Lo que avanzas se guarda solo. Puedes volver atrás hasta que entregues.</p>
      </Tarjeta>
    );
  } else if (pregunta) {
    const n = forma.preguntas.indexOf(pregunta) + 1;
    vista = (
      <Tarjeta key={item} kicker={`Pregunta ${n} de ${forma.preguntas.length}`} titulo={pregunta.consigna}>
        <Responder pregunta={pregunta} valor={respuestas[pregunta.id]} cambiar={(v) => setRespuestas((r) => ({ ...r, [pregunta.id]: v }))} />
      </Tarjeta>
    );
    const correctas = pregunta.tipo === "opcion"
      ? (pregunta.opciones ?? []).filter((o) => pregunta.clave.includes(o.id)).map((o) => o.texto)
      : pregunta.clave;
    clave = (
      <>
        <p className="revision-mide">Mide: <b>{TEMAS[pregunta.contenido] ?? pregunta.contenido}</b> · Unidad {pregunta.unidad} · {pregunta.puntos} {pregunta.puntos === 1 ? "punto" : "puntos"}</p>
        <p><b>{pregunta.tipo === "opcion" ? "Respuesta correcta:" : "Respuestas aceptadas:"}</b> {correctas.join(" · ")}</p>
        <p>{pregunta.porque}</p>
      </>
    );
  } else {
    vista = (
      <Tarjeta key={item} kicker="Párrafo" titulo={forma.parrafo.consigna}>
        <CajaTexto etiqueta="Corrige aquí mismo" maximo={MAX_PARRAFO} valor={parrafo ?? forma.parrafo.texto} cambiar={setParrafo} />
        <details className="prueba-original">
          <summary>Ver el párrafo original</summary>
          <p className="prueba-texto">{forma.parrafo.texto}</p>
        </details>
      </Tarjeta>
    );
    clave = (
      <>
        <p className="revision-mide">{forma.parrafo.errores.length} errores · {forma.parrafo.puntos} puntos</p>
        <ol className="revision-errores">
          {forma.parrafo.errores.map((e) => (
            <li key={e.id}><s>{e.fragmento}</s> → <b>{e.correccion[0]}</b> <span>({TEMAS[e.contenido] ?? e.contenido})</span></li>
          ))}
        </ol>
      </>
    );
  }

  return (
    <>
      <nav className="revision-indice" aria-label={`Pantallas de la versión ${letra}`}>
        {pantallas.map((p, i) => (
          <button
            key={p} type="button" aria-current={i === paso ? "step" : undefined}
            data-revisada={revisada(letra, marcas[claveDe(letra, p)]) || undefined} onClick={() => ir(i)}
            aria-label={`${p === "instrucciones" ? "Instrucciones" : p === "parrafo" ? "Párrafo" : `Pregunta ${i}`}${revisada(letra, marcas[claveDe(letra, p)]) ? ", revisada" : ""}`}
          >
            {p === "instrucciones" ? "Inicio" : p === "parrafo" ? "Párrafo" : i}
          </button>
        ))}
      </nav>
      <div className="revision-dos">
        <section className="revision-alumno" aria-label="Lo que ve el alumno">
          <p className="revision-rotulo">Versión {letra} · Así la ve el alumno</p>
          <div className="prueba-barra" aria-hidden><span style={{ width: `${(paso / (pantallas.length - 1)) * 100}%` }} /></div>
          {vista}
          <nav className="prueba-acciones entre" aria-label="Avanzar">
            {paso > 0 && <button type="button" className="prueba-btn" onClick={() => ir(paso - 1)}>Anterior</button>}
            {paso < pantallas.length - 1 && <button type="button" className="prueba-btn principal" onClick={() => ir(paso + 1)}>{paso === 0 ? "Empezar" : "Siguiente"}</button>}
          </nav>
        </section>
        <Panel
          key={`${letra}/${item}`} parte={letra} item={item} marca={marcas[claveDe(letra, item)]} estado={estados[claveDe(letra, item)]}
          guardar={guardar} clave={clave} conQuitar={item !== "instrucciones"}
        />
      </div>
    </>
  );
}

function EncuestaRevision({ preguntas, partes, marcas, estados, guardar }: {
  preguntas: ContenidoPrueba["encuesta"]["preguntas"]; partes: string[]; marcas: Revision; estados: Record<string, Estado>; guardar: Guardar;
}) {
  const [paso, setPaso] = useState(0);
  const [respuestas, setRespuestas] = useState<Record<string, string | string[] | undefined>>({});
  const item = `parte-${paso + 1}`;
  const ir = (n: number) => { setPaso(n); window.scrollTo(0, 0); };
  return (
    <>
      <nav className="revision-indice" aria-label="Partes de la encuesta">
        {partes.map((p, i) => (
          <button key={p} type="button" aria-current={i === paso ? "step" : undefined} data-revisada={revisada("encuesta", marcas[claveDe("encuesta", `parte-${i + 1}`)]) || undefined} onClick={() => ir(i)}>{i + 1}</button>
        ))}
      </nav>
      <div className="revision-dos">
        <section className="revision-alumno" aria-label="Lo que ve el alumno">
          <p className="revision-rotulo">Encuesta · Así la ve el alumno · Sin nota</p>
          <Tarjeta key={item} kicker={`Encuesta · Parte ${paso + 1} de ${partes.length}`} titulo={partes[paso]}>
            {preguntas.filter((p) => p.parte === partes[paso]).map((p) => (
              <Habito key={p.id} pregunta={p} valor={respuestas[p.id]} falta={false} cambiar={(v) => setRespuestas((r) => ({ ...r, [p.id]: v }))} />
            ))}
          </Tarjeta>
          <nav className="prueba-acciones entre" aria-label="Avanzar">
            {paso > 0 && <button type="button" className="prueba-btn" onClick={() => ir(paso - 1)}>Anterior</button>}
            {paso < partes.length - 1 && <button type="button" className="prueba-btn principal" onClick={() => ir(paso + 1)}>Siguiente</button>}
          </nav>
        </section>
        <Panel key={item} parte="encuesta" item={item} marca={marcas[claveDe("encuesta", item)]} estado={estados[claveDe("encuesta", item)]} guardar={guardar} clave={null} conQuitar />
      </div>
    </>
  );
}

/** Lo que la docente opina de una pantalla. Los botones se guardan al tocarlos; el comentario, al dejar de escribir. */
function Panel({ parte, item, marca = MARCA_VACIA, estado, guardar, clave, conQuitar }: {
  parte: Parte; item: string; marca?: Marca; estado?: Estado; guardar: Guardar; clave: ReactNode; conQuitar: boolean;
}) {
  const [comentario, setComentario] = useState(marca.comentario);
  const reloj = useRef<ReturnType<typeof setTimeout> | null>(null);
  const actual = useRef(marca);
  actual.current = marca;
  useEffect(() => () => { if (reloj.current) clearTimeout(reloj.current); }, []);
  const escribir = (texto: string) => {
    setComentario(texto);
    if (reloj.current) clearTimeout(reloj.current);
    reloj.current = setTimeout(() => guardar(parte, item, { ...actual.current, comentario: texto }), 900);
  };
  const elegir = (cambio: Partial<Marca>) => guardar(parte, item, { ...marca, comentario, ...cambio });
  const veredictos: [Veredicto, string][] = [["si", "Sí, está bien"], ["cambiar", "Cambiar"], ...(conQuitar ? [["quitar", "Quitar"] as [Veredicto, string]] : [])];

  return (
    <aside className="revision-panel" aria-label="Su revisión de esta pantalla">
      <p className="revision-rotulo">Su revisión · Solo la ve usted</p>
      {clave && (
        <details className="revision-clave">
          <summary>Ver respuesta</summary>
          <div>{clave}</div>
        </details>
      )}
      <fieldset className="revision-grupo">
        <legend>¿El contenido está bien?</legend>
        <div className="revision-botones">
          {veredictos.map(([v, texto]) => (
            <button key={v} type="button" aria-pressed={marca.contenido === v} data-v={v} onClick={() => elegir({ contenido: marca.contenido === v ? null : v })}>{texto}</button>
          ))}
        </div>
      </fieldset>
      <fieldset className="revision-grupo">
        <legend>¿La pantalla se ve y se entiende bien?</legend>
        <div className="revision-botones">
          {(["si", "cambiar"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={marca.diseno === v} data-v={v} onClick={() => elegir({ diseno: marca.diseno === v ? null : v })}>{v === "si" ? "Sí" : "Cambiar"}</button>
          ))}
        </div>
      </fieldset>
      <label className="revision-grupo">
        <span>Comentario {marca.contenido === "cambiar" || marca.diseno === "cambiar" ? "(¿qué cambiaría?)" : "(opcional)"}</span>
        <textarea rows={3} maxLength={MAX_COMENTARIO} value={comentario} onChange={(e) => escribir(e.target.value)} onBlur={() => { if (comentario !== marca.comentario) { if (reloj.current) clearTimeout(reloj.current); guardar(parte, item, { ...marca, comentario }); } }} />
      </label>
      <EstadoGuardado estado={estado} />
    </aside>
  );
}

function EstadoGuardado({ estado }: { estado?: Estado }) {
  if (!estado) return null;
  return <p role="status" className="prueba-estado revision-estado" data-estado={estado === "fallo" ? "fallo" : estado === "guardando" ? "guardando" : "guardado"}>{estado === "fallo" ? "No se guardó" : estado === "guardando" ? "Guardando…" : "Guardado"}</p>;
}

function Consulta({ numero, consulta, marca = MARCA_VACIA, estado, guardar }: {
  numero: number; consulta: ContenidoPrueba["consultas"][number]; marca?: Marca; estado?: Estado; guardar: Guardar;
}) {
  const [texto, setTexto] = useState(marca.comentario);
  const deAcuerdo = marca.contenido === "si";
  return (
    <section className="revision-consulta">
      <h3>{numero}. {consulta.pregunta}</h3>
      <p className="prueba-nota">Nuestra propuesta: {consulta.propuesta}</p>
      <div className="revision-botones">
        <button type="button" aria-pressed={deAcuerdo} data-v="si" onClick={() => {
          const comentario = !deAcuerdo && texto.trim() === "" ? "De acuerdo con la propuesta." : texto;
          setTexto(comentario);
          guardar("consultas", consulta.id, { ...marca, contenido: deAcuerdo ? null : "si", comentario });
        }}>De acuerdo</button>
      </div>
      <label className="revision-grupo">
        <span>Su respuesta</span>
        <textarea rows={2} maxLength={MAX_COMENTARIO} value={texto} onChange={(e) => setTexto(e.target.value)} onBlur={() => { if (texto !== marca.comentario) guardar("consultas", consulta.id, { ...marca, comentario: texto }); }} />
      </label>
      <EstadoGuardado estado={estado} />
    </section>
  );
}

function Enviar({ progreso, marca = MARCA_VACIA, estado, guardar }: { progreso: Progreso; marca?: Marca; estado?: Estado; guardar: Guardar }) {
  const [texto, setTexto] = useState(marca.comentario);
  const faltan = (Object.entries(progreso) as [string, readonly [number, number]][]).filter(([, [h, t]]) => h < t);
  const nombres: Record<string, string> = { A: "Versión A", B: "Versión B", encuesta: "Encuesta", consultas: "Consultas" };
  const enviada = marca.contenido === "si";
  return (
    <Tarjeta kicker="Último paso" titulo={enviada ? "Revisión enviada. Gracias" : "Envíe su revisión"} enfocar>
      {faltan.length === 0 ? <p>Revisó todas las pantallas.</p> : (
        <p>Aún faltan pantallas por revisar en: {faltan.map(([k, [h, t]]) => `${nombres[k]} (${h} de ${t})`).join(", ")}. Puede enviarla igual: lo que falte lo veremos con usted.</p>
      )}
      <label className="revision-grupo">
        <span>Comentario general (opcional)</span>
        <textarea rows={4} maxLength={MAX_COMENTARIO} value={texto} onChange={(e) => setTexto(e.target.value)} />
      </label>
      <div className="prueba-acciones">
        <button type="button" className="prueba-btn principal" onClick={() => guardar("general", "envio", { contenido: "si", diseno: null, comentario: texto })}>
          {enviada ? "Actualizar mi revisión" : "Enviar revisión"}
        </button>
      </div>
      <EstadoGuardado estado={estado} />
      {enviada && <p className="prueba-nota">El equipo de EDÜKA ya puede ver su revisión. Puede volver y cambiar algo cuando quiera.</p>}
    </Tarjeta>
  );
}
