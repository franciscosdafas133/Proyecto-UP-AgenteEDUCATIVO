"use client";

import { useState } from "react";
import { esRespuestaAntigua } from "@/lib/analisis-grupos";
import type { ItemQuiz } from "@/lib/quiz-practico";
import { buscarEnSopa, filasSopa, palabraEnTramo, palabrasDeValor, tramoSopa, type Celda } from "@/lib/quiz-sopa";
import AnalisisGrupos from "./AnalisisGrupos";

export function ImagenQuiz({ item }: { item: ItemQuiz }) {
  if (!item.imagen?.src) return null;
  // Data URI del banco: next/image no optimiza nada aquí.
  // eslint-disable-next-line @next/next/no-img-element
  return <img className="quiz-imagen" src={item.imagen.src} alt={item.imagen.alt} />;
}

export function etiquetaOpcion(item: ItemQuiz, opcion: string): string {
  if (!opcion) return "";
  const texto = item.texto.trim();
  const palabras = texto ? texto.split(/\s+/) : [];
  if (item.formato === "adjetivos" || item.formato === "adverbios") {
    if (!/^\d+$/.test(opcion)) return opcion;
    const indice = Number(opcion);
    return indice < palabras.length ? `${palabras[indice]} (${indice + 1})` : opcion;
  }
  const corte = opcion.match(/^(\d+) (S\/P|P\/S)$/);
  if (corte) {
    const indice = Number(corte[1]);
    if (indice >= 1 && indice < palabras.length) {
      return `${palabras[indice - 1]} | ${palabras[indice]} · ${corte[2]}`;
    }
    return opcion;
  }
  if (opcion === "ST/P") return "Sujeto tácito (ST/P)";
  if (opcion === "OU – P") return "Oración unimembre (OU – P)";
  return opcion;
}

export function placeholderCampo(etiqueta: string): string | undefined {
  if (/sep[aá]ral[oa]s con comas|separad[oa]s con comas/i.test(etiqueta)) {
    return "Ej.: palabra 1, palabra 2";
  }
  return undefined;
}

function SopaLetras({ item, valor, elegir, ocupado }: {
  item: ItemQuiz; valor: string | undefined; elegir: (valor: string) => void; ocupado: boolean;
}) {
  const filas = filasSopa(item.texto);
  const halladas = palabrasDeValor(valor);
  const [inicio, setInicio] = useState<Celda | null>(null);
  const [aviso, setAviso] = useState("");
  const marcadas = new Set(halladas.flatMap((p) => buscarEnSopa(filas, p) ?? []).map(([y, x]) => `${y},${x}`));
  const tocar = (celda: Celda) => {
    if (!inicio) { setInicio(celda); setAviso(""); return; }
    setInicio(null);
    const tramo = tramoSopa(inicio, celda);
    if (!tramo) { setAviso("Elige la última letra en la misma fila, columna o diagonal que la primera."); return; }
    const palabra = palabraEnTramo(filas, tramo).toLowerCase();
    if (halladas.some((p) => p.toLowerCase() === palabra)) { setAviso(`«${palabra}» ya está en tu lista.`); return; }
    setAviso("");
    elegir([...halladas, palabra].join(", "));
  };
  return <>
    <p className="quiz-marcar-ayuda">Haz clic en la primera letra de una palabra y luego en la última. Puede ir en horizontal,
      vertical o diagonal, y en cualquier sentido.</p>
    <div className="quiz-sopa" role="group" aria-label="Sopa de letras">
      {filas.map((fila, y) => <div className="quiz-sopa-fila" key={y}>
        {[...fila].map((letra, x) => {
          const elegida = inicio?.[0] === y && inicio?.[1] === x;
          return <button type="button" key={x} disabled={ocupado} aria-pressed={elegida}
            aria-label={`Fila ${y + 1}, columna ${x + 1}: ${letra}`}
            className={[elegida && "inicio", marcadas.has(`${y},${x}`) && "hallada"].filter(Boolean).join(" ") || undefined}
            onClick={() => tocar([y, x])}>{letra}</button>;
        })}
      </div>)}
    </div>
    <p className="quiz-sopa-aviso" role="status">{aviso}</p>
    <div className="quiz-sopa-lista" aria-label="Palabras encontradas">
      {halladas.length ? halladas.map((palabra) => <span key={palabra}>{palabra}
        <button type="button" disabled={ocupado} aria-label={`Quitar ${palabra}`}
          onClick={() => elegir(halladas.filter((p) => p !== palabra).join(", "))}>×</button>
      </span>) : <small>Todavía no marcaste ninguna palabra.</small>}
    </div>
  </>;
}

const LARGO_PARRAFO = 280;

function esCampoParrafo(item: ItemQuiz, campo: ItemQuiz["campos"][number]): boolean {
  if (campo.opciones.length > 0) return false;
  if (item.formato === "redaccion") return true;
  if (item.formato === "conjunciones" || placeholderCampo(campo.etiqueta)) return false;
  const libres = item.campos.filter((c) => !c.opciones.length);
  const largo = item.texto.trim().length;
  return largo / libres.length >= LARGO_PARRAFO;
}

export default function RespuestaQuiz({ item, valores, elegir, ocupado }: {
  item: ItemQuiz; valores: Record<string, string>; elegir: (id: string, valor: string) => void; ocupado: boolean;
}) {
  const texto = item.texto.trim();
  const palabras = texto ? texto.split(/\s+/) : [];
  const porId = new Map(item.campos.map((campo) => [campo.id, campo]));
  const selector = (id: string, etiqueta?: string, bloqueado = false) => {
    const campo = porId.get(id);
    if (!campo) return null;
    return <select aria-label={etiqueta ?? campo.etiqueta} value={valores[id] ?? ""} disabled={ocupado || bloqueado}
      onChange={(evento) => elegir(id, evento.target.value)}>
      <option value="">—</option>
      {campo.opciones.map((opcion) => <option key={opcion} value={opcion}>{etiquetaOpcion(item, opcion)}</option>)}
    </select>;
  };

  if (item.formato === "sintaxis") {
    if (!esRespuestaAntigua(valores)) {
      return <AnalisisGrupos key={item.id} item={item} valores={valores} elegir={elegir} ocupado={ocupado} />;
    }
    return <>
      <label className="quiz-campo">Límite entre sujeto y predicado {selector("limite")}</label>
      {valores.limite?.endsWith(" P/S") && <label className="quiz-campo">Vuelta al predicado (si corresponde)
        {selector("limite2")}
      </label>}
      <div className="quiz-palabras">
        {palabras.map((palabra, i) => <label key={i}>{palabra}
          {selector(String(i), `Sigla de ${palabra}, palabra ${i + 1}`, !valores.limite)}</label>)}
      </div>
    </>;
  }
  if (item.formato === "puntuacion" || item.formato === "proposiciones") {
    return <div className="quiz-limites">
      {selector("0", "Antes de la primera palabra")}
      {palabras.map((palabra, i) => <span key={i}>
        {palabra}{selector(String(i + 1), `Después de ${palabra}, palabra ${i + 1}`)}
      </span>)}
    </div>;
  }
  if (item.formato === "sopa") {
    return <SopaLetras item={item} valor={valores["0"]} elegir={(valor) => elegir("0", valor)} ocupado={ocupado} />;
  }
  if (item.formato === "marcar") {
    // Valor «x» = marcada; vacío = sin marcar. Es la clave que guarda el banco.
    return <>
      <p className="quiz-marcar-ayuda">Haz clic en cada palabra que quieras subrayar o marcar (vuelve a hacer clic para quitarla).</p>
      <div className="quiz-marcar" role="group" aria-label={item.enunciado}>
        {palabras.map((palabra, i) => {
          const marcada = valores[String(i)] === "x";
          return <button type="button" key={i} aria-pressed={marcada} disabled={ocupado}
            className={marcada ? "marcada" : undefined}
            onClick={() => elegir(String(i), marcada ? "" : "x")}>{palabra}</button>;
        })}
      </div>
    </>;
  }
  if (item.formato === "adjetivos" || item.formato === "adverbios") {
    return <>
      <p className="practica-cita">{item.texto}</p>
      <div className="quiz-palabras">
        {palabras.map((palabra, i) => <label key={i}>{palabra}{selector(String(i), `Palabra que modifica ${palabra}, posición ${i + 1}`)}</label>)}
      </div>
    </>;
  }
  return <>
    <ImagenQuiz item={item} />
    {item.texto && <p className="practica-cita quiz-texto">{item.texto}</p>}
    {item.campos.map((campo) => <label className="quiz-campo" key={campo.id}>
      {campo.etiqueta}
      {campo.opciones.length ? selector(campo.id) : esCampoParrafo(item, campo)
        ? <textarea maxLength={5000} value={valores[campo.id] ?? ""} disabled={ocupado}
            onChange={(evento) => elegir(campo.id, evento.target.value)} rows={7} />
        : <input type="text" autoComplete="off" maxLength={800} placeholder={placeholderCampo(campo.etiqueta)}
            value={valores[campo.id] ?? ""} disabled={ocupado} onChange={(evento) => elegir(campo.id, evento.target.value)} />}
    </label>)}
  </>;
}
