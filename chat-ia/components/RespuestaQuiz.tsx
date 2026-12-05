"use client";

import type { ItemQuiz } from "@/lib/quiz-practico";

export function etiquetaOpcion(item: ItemQuiz, opcion: string): string {
  const palabras = item.texto.split(/\s+/);
  if (item.formato === "adjetivos" || item.formato === "adverbios") {
    return `${palabras[Number(opcion)]} (${Number(opcion) + 1})`;
  }
  const corte = opcion.match(/^(\d+) (S\/P|P\/S)$/);
  if (corte) {
    const indice = Number(corte[1]);
    return `${palabras[indice - 1]} | ${palabras[indice]} · ${corte[2]}`;
  }
  if (opcion === "ST/P") return "Sujeto tácito (ST/P)";
  if (opcion === "OU – P") return "Oración unimembre (OU – P)";
  return opcion;
}

export default function RespuestaQuiz({ item, valores, elegir, ocupado }: {
  item: ItemQuiz; valores: Record<string, string>; elegir: (id: string, valor: string) => void; ocupado: boolean;
}) {
  const palabras = item.texto.split(/\s+/);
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
  if (item.formato === "marcar") {
    // Valor «x» = marcada; vacío = sin marcar. Es la clave que guarda el banco.
    return <div className="quiz-marcar" role="group" aria-label={item.enunciado}>
      {palabras.map((palabra, i) => {
        const marcada = valores[String(i)] === "x";
        return <button type="button" key={i} aria-pressed={marcada} disabled={ocupado}
          className={marcada ? "marcada" : undefined}
          onClick={() => elegir(String(i), marcada ? "" : "x")}>{palabra}</button>;
      })}
    </div>;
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
    {item.texto && <p className="practica-cita quiz-texto">{item.texto}</p>}
    {item.campos.map((campo) => <label className="quiz-campo" key={campo.id}>
      {campo.etiqueta}
      {campo.opciones.length ? selector(campo.id) : item.formato === "redaccion"
        ? <textarea maxLength={5000} value={valores[campo.id] ?? ""} disabled={ocupado}
            onChange={(evento) => elegir(campo.id, evento.target.value)} rows={7} />
        : <input type="text" autoComplete="off" maxLength={800} value={valores[campo.id] ?? ""}
            disabled={ocupado} onChange={(evento) => elegir(campo.id, evento.target.value)} />}
    </label>)}
  </>;
}
