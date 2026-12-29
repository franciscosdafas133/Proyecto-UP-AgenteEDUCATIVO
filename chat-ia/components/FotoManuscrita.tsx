"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { RevisionFoto } from "@/app/api/foto/route";
import { faltaAviso } from "@/lib/aviso-cliente";
import { MAX_CONSULTA_FOTO, PEDIR_CONSULTA_FOTO } from "@/lib/consulta-foto";
import { paginaImpresa, paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { prepararFoto, TIPOS_FOTO } from "@/lib/preparar-foto";
import { temaPorId } from "@/lib/temas";

type Lectura = { id: string; token: string; texto: string };

export default function FotoManuscrita({ usarTexto, tema, desactivado = false, archivoInicial, consultaInicial = "" }: {
  usarTexto?: (texto: string) => void; tema?: string; desactivado?: boolean;
  /** Archivo elegido con el clip del chat: se lee apenas aparece la tarjeta. */
  archivoInicial?: File;
  consultaInicial?: string;
}) {
  const archivo = useRef<HTMLInputElement>(null);
  const campoConsulta = useRef<HTMLInputElement>(null);
  const avisoConsultaId = useId();
  const [consulta, setConsulta] = useState(consultaInicial);
  const [faltaConsulta, setFaltaConsulta] = useState(false);
  const [lectura, setLectura] = useState<Lectura | null>(null);
  const [incompleta, setIncompleta] = useState(false);
  const [texto, setTexto] = useState("");
  const [editando, setEditando] = useState(false);
  const [ocupado, setOcupado] = useState("");
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState<RevisionFoto | null>(null);

  async function leer(fichero: File) {
    setOcupado("Leyendo tu página…");
    setError("");
    setResultado(null);
    setLectura(null);
    setIncompleta(false);
    setEditando(false);
    try {
      const imagen = await prepararFoto(fichero);
      const res = await fetch("/api/foto", { method: "POST", body: imagen, headers: { "Content-Type": "image/jpeg" } });
      if (await faltaAviso(res)) return;
      const dato = await res.json();
      if (!res.ok) throw new Error(dato.error ?? "No pude leer la página.");
      if (dato.incompleta) {
        setIncompleta(true);
        return;
      }
      if (!dato.legible) throw new Error("No pude leer bien la página. Carga otra foto con más luz y enfoque.");
      setLectura(dato);
      setTexto(dato.texto);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No pude leer la página.");
    } finally {
      setOcupado("");
      if (archivo.current) archivo.current.value = "";
    }
  }

  const inicial = useRef(archivoInicial);
  useEffect(() => {
    if (inicial.current) void leer(inicial.current);
    inicial.current = undefined;
    // El archivo inicial se lee una sola vez.
  }, []);

  async function confirmar() {
    if (!lectura || !texto.trim()) return;
    const pregunta = consulta.trim();
    if (!usarTexto && !pregunta) {
      setFaltaConsulta(true);
      campoConsulta.current?.focus();
      return;
    }
    setOcupado(usarTexto ? "Confirmando transcripción…" : "Revisando tu texto…");
    setError("");
    try {
      const res = await fetch("/api/foto", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: lectura.id, token: lectura.token, texto, tema,
          ...(usarTexto ? { destino: "quiz" } : { destino: "revision", consulta: pregunta }) }),
      });
      if (await faltaAviso(res)) return;
      const dato = await res.json();
      if (!res.ok) throw new Error(dato.error ?? "No pude revisar el texto.");
      setLectura(null);
      if (usarTexto) usarTexto(texto);
      else setResultado(dato);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No pude revisar el texto.");
    } finally {
      setOcupado("");
    }
  }

  const bloqueado = Boolean(ocupado) || desactivado;
  return <div className="quiz-foto" aria-busy={Boolean(ocupado)}>
    <div className="practica-acciones">
      <input ref={archivo} type="file" accept={TIPOS_FOTO} hidden
        onChange={(e) => { const file = e.target.files?.[0]; if (file) void leer(file); }} />
      <button type="button" className="practica-btn" disabled={bloqueado}
        aria-busy={Boolean(ocupado) && !lectura} onClick={() => archivo.current?.click()}>
        {incompleta ? "Subir una porción de la página" : lectura || resultado ? "Cargar otra página" : "Cargar imagen o PDF"}
      </button>
    </div>
    {ocupado && <p role="status">{ocupado}</p>}
    {error && <p className="practica-msg aviso" role="alert">{error}</p>}
    {incompleta && <p className="practica-msg aviso" role="alert">
      La transcripción quedó incompleta. Sube una foto de una porción de la página que quieras revisar.
    </p>}
    {!usarTexto && !resultado && <>
      <label className="quiz-campo">¿Qué quieres que revise?
        <input ref={campoConsulta} type="text" value={consulta} required maxLength={MAX_CONSULTA_FOTO}
          disabled={bloqueado} placeholder="¿Mi párrafo es analizante?"
          aria-invalid={faltaConsulta ? true : undefined}
          aria-describedby={faltaConsulta ? avisoConsultaId : undefined}
          onChange={(e) => { setConsulta(e.target.value); setFaltaConsulta(false); }} />
      </label>
      {faltaConsulta && <p id={avisoConsultaId} className="practica-msg aviso" role="alert">{PEDIR_CONSULTA_FOTO}</p>}
    </>}
    {lectura && <>
      {editando ? <label className="quiz-campo">Corrige lo que leyó EDÜKA
        <textarea value={texto} maxLength={5000} rows={7} disabled={bloqueado} onChange={(e) => setTexto(e.target.value)} />
      </label> : <><h3>Lo que leyó EDÜKA</h3><p className="practica-cita quiz-texto">{texto}</p></>}
      <div className="practica-acciones">
        <button type="button" className="practica-btn principal" disabled={bloqueado || !texto.trim()}
          aria-busy={Boolean(ocupado)} onClick={() => void confirmar()}>{editando ? "Confirmar lectura" : "Sí, es lo que escribí"}</button>
        {!editando && <button type="button" className="practica-btn" disabled={bloqueado}
          onClick={() => setEditando(true)}>Corregir la lectura</button>}
      </div>
    </>}
    {resultado && <>
      <h3>Revisión</h3><p className="quiz-texto">{paginasImpresasEnTexto(resultado.comentario)}</p>
      {resultado.errores.map((e, i) => {
        const pag = paginaImpresa(e.pagina);
        return <div key={i} className="practica-msg info">
          <b>{e.tipo}</b>{temaPorId(e.tema)?.nombre !== e.tipo ? ` · ${temaPorId(e.tema)?.nombre ?? e.tema}` : ""}{pag !== null ? ` · p. ${pag}` : ""}
          <p>{e.fragmento}</p>
          <p>{paginasImpresasEnTexto(e.pregunta)}</p>
        </div>;
      })}
    </>}
  </div>;
}
