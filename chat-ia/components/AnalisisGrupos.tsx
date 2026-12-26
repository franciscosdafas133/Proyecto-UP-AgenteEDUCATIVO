"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import {
  cruzaLimite,
  enSujeto,
  estadoDePuntos,
  etiquetaSigla,
  etiquetaSujeto,
  limitesASujeto,
  palabrasDeOracion,
  parsearGrupos,
  pisaOtroGrupo,
  serializarGrupos,
  siglasDeItem,
  sujetoALimites,
  textoTramo,
  type EstadoGrupo,
  type GrupoMarcado,
  type Sujeto,
} from "@/lib/analisis-grupos";
import type { ItemQuiz, ResultadoQuiz } from "@/lib/quiz-practico";
import "./analisis-grupos.css";

const ETIQUETA_ESTADO: Record<EstadoGrupo | "no-pedido", string> = {
  bien: "✓ Correcto",
  medias: "~ A medias",
  mal: "✗ Incorrecto",
  "no-pedido": "No se pedía",
};

function corteAntes(indice: number, sujeto: Sujeto | null, totalPalabras: number): string | null {
  if (!sujeto) return null;
  if (indice === 0 && sujeto.tipo === "tacito") return "ST/P";
  if (indice === 0 && sujeto.tipo === "unimembre") return "OU – P";
  if (sujeto.tipo !== "tramo") return null;
  if (sujeto.inicio > 0 && indice === sujeto.inicio) return "P/S";
  if (sujeto.fin + 1 < totalPalabras && indice === sujeto.fin + 1) return "S/P";
  return null;
}

function posicionEnGrupo(indice: number, grupo: Pick<GrupoMarcado, "inicio" | "fin">): "unico" | "inicio" | "medio" | "fin" {
  if (grupo.inicio === grupo.fin) return "unico";
  if (indice === grupo.inicio) return "inicio";
  if (indice === grupo.fin) return "fin";
  return "medio";
}

function grupoDePalabra(indice: number, grupos: readonly GrupoMarcado[]): { grupo: GrupoMarcado; orden: number } | null {
  for (let i = 0; i < grupos.length; i += 1) {
    if (indice >= grupos[i].inicio && indice <= grupos[i].fin) {
      return { grupo: grupos[i], orden: i };
    }
  }
  return null;
}

const SIGNIFICADO_CORTE: Record<string, string> = {
  "S/P": "termina el sujeto y empieza el predicado",
  "P/S": "termina el predicado y empieza el sujeto",
};

function LeyendaCortes({ sujeto, total }: { sujeto: Sujeto | null; total: number }) {
  const cortes = Array.from({ length: total }, (_, i) => corteAntes(i, sujeto, total))
    .filter((c): c is string => c !== null && c in SIGNIFICADO_CORTE);
  if (!cortes.length) return null;
  return <p className="ag-leyenda">
    {cortes.map((corte) => <span key={corte}><strong>{corte}:</strong> {SIGNIFICADO_CORTE[corte]}.</span>)}
  </p>;
}

export default function AnalisisGrupos({ item, valores, elegir, ocupado }: {
  item: ItemQuiz;
  valores: Record<string, string>;
  elegir: (id: string, valor: string) => void;
  ocupado: boolean;
}) {
  const palabras = palabrasDeOracion(item.texto);
  const siglas = siglasDeItem(item);
  const sujeto = limitesASujeto(valores.limite, valores.limite2, palabras.length);
  const grupos = parsearGrupos(valores.grupos, palabras.length, siglas);

  const [modo, setModo] = useState<"sujeto" | "grupos">(() => (sujeto ? "grupos" : "sujeto"));
  const [inicioSujeto, setInicioSujeto] = useState<number | null>(null);
  const [inicioGrupo, setInicioGrupo] = useState<number | null>(null);
  // Tramo del menú de función. Sigue abierto después de guardar: el teclado escribe la sigla letra por letra (N, P → NP)
  // y cada letra cambia el valor. Al salir no se cierra solo, para que los botones de abajo no se muevan bajo el dedo.
  const [tramoAbierto, setTramoAbierto] = useState<Pick<GrupoMarcado, "inicio" | "fin"> | null>(null);
  const idxAbierto = grupos.findIndex((g) => g.inicio === tramoAbierto?.inicio && g.fin === tramoAbierto.fin);
  const tramoPendiente = idxAbierto < 0 ? tramoAbierto : null;
  const listados = grupos.filter((_, i) => i !== idxAbierto);
  const [aviso, setAviso] = useState({ texto: "", error: false });
  const avisar = (texto: string, error = false) => setAviso({ texto, error });
  const menuRef = useRef<HTMLSelectElement | null>(null);
  const oracionRef = useRef<HTMLDivElement | null>(null);
  // Las palabras nunca se desmontan: recogen el foco antes de que desaparezca el control que se tocó.
  const enfocarPalabra = (indice: number) =>
    oracionRef.current?.querySelectorAll("button")[indice]?.focus({ preventScroll: true });
  const primeraPalabra = sujeto?.tipo === "tramo" ? sujeto.inicio : 0;

  const modoEfectivo: "sujeto" | "grupos" = sujeto ? modo : "sujeto";

  const eligiendoFuncion = tramoPendiente !== null;
  useEffect(() => {
    if (eligiendoFuncion && !ocupado) menuRef.current?.focus();
  }, [eligiendoFuncion, ocupado]);

  function guardar(nuevoSujeto: Sujeto | null, nuevosGrupos: readonly GrupoMarcado[]): boolean {
    const limites = sujetoALimites(nuevoSujeto, palabras.length);
    if (!limites) return false;
    elegir("limite", limites.limite);
    elegir("limite2", limites.limite2);
    elegir("grupos", serializarGrupos(nuevosGrupos));
    return true;
  }

  function aplicarSujeto(nuevo: Sujeto) {
    if (ocupado) return;
    if (!sujetoALimites(nuevo, palabras.length)) {
      setInicioSujeto(null);
      avisar("El sujeto no puede ser toda la oración. Deja al menos una palabra para el predicado o elige «Oración unimembre».", true);
      return;
    }
    const validos = grupos.filter((g) => !cruzaLimite(g.inicio, g.fin, nuevo, palabras.length));
    const quitados = grupos.filter((g) => !validos.includes(g))
      .map((g) => `«${textoTramo(palabras, g.inicio, g.fin)}»`);
    guardar(nuevo, validos);
    setInicioSujeto(null);
    setInicioGrupo(null);
    setTramoAbierto(null);
    setModo("grupos");
    avisar(quitados.length > 0
      ? `Sujeto actualizado. Se ${quitados.length === 1 ? "quitó 1 grupo que cruzaba" : `quitaron ${quitados.length} grupos que cruzaban`} el nuevo límite: ${quitados.join(", ")}.`
      : `Guardado. ${etiquetaSujeto(nuevo, palabras)}.`);
  }

  function avisoTramoPerdido(): string {
    if (!tramoPendiente) return "";
    return `No se guardó «${textoTramo(palabras, tramoPendiente.inicio, tramoPendiente.fin)}»: faltaba su función. `;
  }

  function tocarPalabra(indice: number) {
    if (ocupado) return;
    if (modoEfectivo === "sujeto") {
      if (inicioSujeto === null) {
        setInicioSujeto(indice);
        avisar(`Primera palabra del sujeto: «${textoTramo(palabras, indice, indice)}». Toca la última palabra (o la misma si es una sola).`);
        return;
      }
      aplicarSujeto({ tipo: "tramo", inicio: Math.min(inicioSujeto, indice), fin: Math.max(inicioSujeto, indice) });
      return;
    }

    if (inicioGrupo === null) {
      setTramoAbierto(null);
      setInicioGrupo(indice);
      avisar(`${avisoTramoPerdido()}Inicio del grupo: «${textoTramo(palabras, indice, indice)}». Toca la última palabra (o la misma si es una sola).`);
      return;
    }
    const inicio = Math.min(inicioGrupo, indice);
    const fin = Math.max(inicioGrupo, indice);
    setInicioGrupo(null);
    if (cruzaLimite(inicio, fin, sujeto, palabras.length)) {
      avisar("Un grupo no puede cruzar entre el sujeto y el predicado.", true);
      return;
    }
    if (pisaOtroGrupo(inicio, fin, grupos)) {
      avisar("Ese grupo pisa otro que ya marcaste.", true);
      return;
    }
    setTramoAbierto({ inicio, fin });
    avisar(`Grupo seleccionado: «${textoTramo(palabras, inicio, fin)}». Elige su función.`);
  }

  function guardarGrupoNuevo(sigla: string) {
    if (ocupado || !sigla || !tramoPendiente) return;
    const { inicio, fin } = tramoPendiente;
    guardar(sujeto, [...grupos, { inicio, fin, sigla }]);
    avisar(`Grupo guardado: «${textoTramo(palabras, inicio, fin)}» (${etiquetaSigla(sigla)}).`);
  }

  function cambiarFuncionGrupo(indiceGrupo: number, sigla: string) {
    if (ocupado || !sigla || !grupos[indiceGrupo]) return;
    const actual = grupos[indiceGrupo];
    guardar(sujeto, grupos.map((g, i) => (i === indiceGrupo ? { ...g, sigla } : g)));
    avisar(`Función cambiada: «${textoTramo(palabras, actual.inicio, actual.fin)}» (${etiquetaSigla(sigla)}).`);
  }

  function quitarGrupo(indiceGrupo: number) {
    if (ocupado || !grupos[indiceGrupo]) return;
    const actual = grupos[indiceGrupo];
    guardar(sujeto, grupos.filter((_, i) => i !== indiceGrupo));
    if (indiceGrupo === idxAbierto) setTramoAbierto(null);
    enfocarPalabra(actual.inicio);
    avisar(`Grupo quitado: «${textoTramo(palabras, actual.inicio, actual.fin)}».`);
  }

  function abrirModoSujeto() {
    if (ocupado) return;
    enfocarPalabra(primeraPalabra);
    setModo("sujeto");
    setInicioSujeto(null);
    setInicioGrupo(null);
    setTramoAbierto(null);
    avisar(avisoTramoPerdido());
  }

  function cancelarSeleccion() {
    if (ocupado) return;
    const elegida = inicioSujeto ?? inicioGrupo ?? tramoAbierto?.inicio;
    if (elegida !== undefined) enfocarPalabra(elegida);
    setInicioSujeto(null);
    setInicioGrupo(null);
    setTramoAbierto(null);
    avisar("");
  }

  return <div className="ag-raiz" onKeyDown={(e) => { if (e.key === "Escape") cancelarSeleccion(); }}>
    {/* Entre el primer toque y el segundo, nada de aquí cambia: si cambiara de alto, la oración se movería bajo el dedo. */}
    <div className="ag-barra">
      {modoEfectivo === "sujeto" ? <>
        <p className="ag-ayuda">
          <strong>Paso 1 · Sujeto:</strong>{" "}
          toca su primera y su última palabra (dos veces si es una sola), o elige una opción.
        </p>
        <div className="ag-acciones">
          <button type="button" className="ag-btn" disabled={ocupado}
            aria-pressed={sujeto?.tipo === "tacito"}
            onClick={() => { enfocarPalabra(0); aplicarSujeto({ tipo: "tacito" }); }}>Sujeto tácito</button>
          <button type="button" className="ag-btn" disabled={ocupado}
            aria-pressed={sujeto?.tipo === "unimembre"}
            onClick={() => { enfocarPalabra(0); aplicarSujeto({ tipo: "unimembre" }); }}>Oración unimembre</button>
          {sujeto && <button type="button" className="ag-btn" disabled={ocupado}
            onClick={() => { enfocarPalabra(primeraPalabra); setModo("grupos"); setInicioSujeto(null); avisar(""); }}>Volver a grupos</button>}
        </div>
      </> : <>
        <div className="ag-sujeto-resumen">
          <span className="ag-sujeto-texto">{etiquetaSujeto(sujeto, palabras)}</span>
          <button type="button" className="ag-btn" disabled={ocupado} onClick={abrirModoSujeto}>Cambiar sujeto</button>
        </div>
        <p className="ag-ayuda">
          <strong>Paso 2 · Grupos:</strong>{" "}
          toca la primera y la última palabra de un grupo (en cualquier orden).
        </p>
      </>}
    </div>

    <div ref={oracionRef} className="ag-oracion" role="group" aria-label="Oración para analizar">
      {palabras.map((palabra, i) => {
        const corte = corteAntes(i, sujeto, palabras.length);
        const marca = grupoDePalabra(i, grupos);
        const esInicio = (modoEfectivo === "sujeto" && inicioSujeto === i)
          || (modoEfectivo === "grupos" && inicioGrupo === i);
        const esPendiente = modoEfectivo === "grupos" && tramoPendiente !== null
          && i >= tramoPendiente.inicio && i <= tramoPendiente.fin;
        const tramo = marca?.grupo ?? (esPendiente ? tramoPendiente : null);
        const zona = sujeto ? (enSujeto(i, sujeto) ? "sujeto" : "predicado") : "";
        const descripcion = [
          palabra,
          `palabra ${i + 1}`,
          zona,
          marca ? `grupo ${etiquetaSigla(marca.grupo.sigla)}` : "",
        ].filter(Boolean).join(", ");

        return <Fragment key={i}>
          {corte && <span className="ag-corte" aria-hidden="true">{corte}</span>}
          <button
            type="button"
            disabled={ocupado}
            aria-pressed={esInicio || esPendiente}
            aria-label={descripcion}
            data-zona={zona || undefined}
            data-grupo={tramo ? posicionEnGrupo(i, tramo) : undefined}
            data-grupo-par={marca ? String(marca.orden % 2) : undefined}
            className={[
              "ag-palabra",
              esInicio && "ag-inicio",
              esPendiente && "ag-pendiente",
              marca && "ag-marcada",
            ].filter(Boolean).join(" ")}
            onClick={() => tocarPalabra(i)}
          >
            <span className="ag-palabra-texto">{palabra}</span>
            {marca && i === marca.grupo.inicio && <span className="ag-palabra-sigla" aria-hidden="true">{marca.grupo.sigla}</span>}
          </button>
        </Fragment>;
      })}
    </div>

    <LeyendaCortes sujeto={sujeto} total={palabras.length} />

    {tramoAbierto && <div className="ag-menu-funcion">
      <label className="ag-menu-label" htmlFor={`ag-nueva-${item.id}`}>
        Función de «{textoTramo(palabras, tramoAbierto.inicio, tramoAbierto.fin)}»
      </label>
      <div className="ag-menu-controles">
        <select
          ref={menuRef}
          id={`ag-nueva-${item.id}`}
          disabled={ocupado}
          value={grupos[idxAbierto]?.sigla ?? ""}
          onChange={(e) => (tramoPendiente ? guardarGrupoNuevo(e.target.value) : cambiarFuncionGrupo(idxAbierto, e.target.value))}
        >
          <option value="" disabled>Elige una función…</option>
          {siglas.map((sigla) => <option key={sigla} value={sigla}>{etiquetaSigla(sigla)}</option>)}
        </select>
        {tramoPendiente
          ? <button type="button" className="ag-btn" disabled={ocupado} onClick={cancelarSeleccion}>Cancelar</button>
          : <button type="button" className="ag-btn" disabled={ocupado}
            aria-label={`Quitar grupo «${textoTramo(palabras, tramoAbierto.inicio, tramoAbierto.fin)}»`}
            onClick={() => quitarGrupo(idxAbierto)}>Quitar</button>}
      </div>
    </div>}

    <p className="ag-aviso" role="status" aria-live="polite" data-error={aviso.error || undefined}>
      {aviso.error && <strong>No se guardó. </strong>}{aviso.texto}
    </p>
    {(inicioSujeto !== null || inicioGrupo !== null) && <div className="ag-acciones">
      <button type="button" className="ag-btn" disabled={ocupado} onClick={cancelarSeleccion}>Cancelar</button>
    </div>}

    {listados.length > 0 && <div className="ag-lista-bloque">
      <p className="ag-lista-titulo">{idxAbierto < 0 ? "Tus grupos" : "Tus otros grupos"} ({listados.length})</p>
      <ul className="ag-lista">
        {listados.map((grupo) => {
          const idx = grupos.indexOf(grupo);
          const frase = textoTramo(palabras, grupo.inicio, grupo.fin);
          return <li className="ag-lista-item" key={`${grupo.inicio}-${grupo.fin}`}>
            <span className="ag-lista-frase">«{frase}»</span>
            <select
              aria-label={`Función de «${frase}»`}
              disabled={ocupado}
              value={grupo.sigla}
              onChange={(e) => cambiarFuncionGrupo(idx, e.target.value)}
            >
              {siglas.map((sigla) => <option key={sigla} value={sigla}>{etiquetaSigla(sigla)}</option>)}
            </select>
            <button
              type="button"
              className="ag-btn ag-quitar"
              disabled={ocupado}
              aria-label={`Quitar grupo «${frase}»`}
              onClick={() => quitarGrupo(idx)}
            >Quitar</button>
          </li>;
        })}
      </ul>
    </div>}
  </div>;
}

export function ResultadoGrupos({ item, respuesta, resultado }: {
  item: ItemQuiz;
  respuesta: Record<string, string> | undefined;
  resultado: ResultadoQuiz;
}) {
  const palabras = palabrasDeOracion(item.texto);
  const sujetoAlumno = limitesASujeto(respuesta?.limite, respuesta?.limite2, palabras.length);
  const limiteMal = resultado.mal.includes("limite") || resultado.mal.includes("limite2");
  const gruposAlumno = resultado.grupos ?? [];
  const clave = resultado.clave;
  const sujetoClave = clave ? limitesASujeto(clave.limite, clave.limite2, palabras.length) : null;
  const gruposClave = clave ? parsearGrupos(clave.grupos, palabras.length) : [];

  return <div className="ag-resultado">
    <div className="ag-resultado-bloque">
      <h3>Tu análisis</h3>
      <div className="ag-res-linea" data-estado={limiteMal ? "mal" : "bien"}>
        <span className="ag-estado" data-estado={limiteMal ? "mal" : "bien"}>
          {limiteMal ? ETIQUETA_ESTADO.mal : ETIQUETA_ESTADO.bien}
        </span>
        <span className="ag-res-texto">{sujetoAlumno ? etiquetaSujeto(sujetoAlumno, palabras) : "No marcaste el sujeto."}</span>
      </div>
      {gruposAlumno.length > 0 ? <ul className="ag-res-lista">
        {gruposAlumno.map((grupo, idx) => {
          const estado = grupo.noPedido ? "no-pedido" : estadoDePuntos(grupo.puntos);
          const frase = textoTramo(palabras, grupo.inicio, grupo.fin);
          return <li className="ag-res-linea" data-estado={estado} key={`${grupo.inicio}-${grupo.fin}-${idx}`}>
            <span className="ag-estado" data-estado={estado}>{ETIQUETA_ESTADO[estado]}</span>
            <span className="ag-res-texto">
              <strong>«{frase}»</strong> · {etiquetaSigla(grupo.sigla)}
            </span>
          </li>;
        })}
      </ul> : <p className="ag-vacio">No marcaste grupos.</p>}
    </div>

    {clave && <div className="ag-resultado-bloque ag-resultado-correcto">
      <h3>Respuesta correcta</h3>
      <p className="ag-res-sujeto">{etiquetaSujeto(sujetoClave, palabras)}</p>
      <div className="ag-oracion ag-oracion-lectura" role="group" aria-label="Oración con análisis correcto">
        {palabras.map((palabra, i) => {
          const corte = corteAntes(i, sujetoClave, palabras.length);
          const marca = grupoDePalabra(i, gruposClave);
          const zona = sujetoClave ? (enSujeto(i, sujetoClave) ? "sujeto" : "predicado") : "";
          return <Fragment key={i}>
            {corte && <span className="ag-corte" aria-hidden="true">{corte}</span>}
            <span
              className={["ag-palabra", "ag-palabra-lectura", marca && "ag-marcada"].filter(Boolean).join(" ")}
              data-zona={zona || undefined}
              data-grupo={marca ? posicionEnGrupo(i, marca.grupo) : undefined}
              data-grupo-par={marca ? String(marca.orden % 2) : undefined}
            >
              <span className="ag-palabra-texto">{palabra}</span>
              {marca && i === marca.grupo.inicio && <span className="ag-palabra-sigla">{marca.grupo.sigla}</span>}
            </span>
          </Fragment>;
        })}
      </div>
      <LeyendaCortes sujeto={sujetoClave} total={palabras.length} />
      {gruposClave.length > 0 && <ul className="ag-res-lista">
        {gruposClave.map((grupo) => <li className="ag-res-linea ag-res-clave-item" key={`${grupo.inicio}-${grupo.fin}`}>
          <span className="ag-res-texto">
            <strong>«{textoTramo(palabras, grupo.inicio, grupo.fin)}»</strong> · {etiquetaSigla(grupo.sigla)}
          </span>
        </li>)}
      </ul>}
    </div>}
  </div>;
}
