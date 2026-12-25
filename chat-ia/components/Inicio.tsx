"use client";

import { useEffect, useRef } from "react";
import type { Inicio as DatosInicio } from "@/lib/inicio";
import { temaPorId, type Tema } from "@/lib/temas";
import { AvatarEduka, LogoUpHorizontal } from "./Marca";

// Sin el prefijo «chat-ia:», que se borra al salir: la guía se abre sola una vez, no en cada ingreso.
const GUIA_VISTA = "eduka-guia-vista";

export default function Inicio({ usuarioId, datos, listo, onPick, onPracticar, onQuiz }: {
  usuarioId: string;
  datos?: DatosInicio;
  /** El historial local y del servidor ya se leyó: antes, el inicio puede verse solo un instante. */
  listo: boolean;
  onPick: (texto: string) => void;
  onPracticar: (tema: Tema | "elegir") => void;
  onQuiz: (pedido: string) => void;
}) {
  const claveGuia = `${GUIA_VISTA}:${usuarioId}`;
  const guia = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const el = guia.current;
    if (!listo || !el) return;
    let vista = false;
    try {
      vista = localStorage.getItem(claveGuia) !== null;
    } catch {}
    if (vista) return;
    el.open = true;
    const marcar = () => {
      try {
        localStorage.setItem(claveGuia, "1");
      } catch {}
    };
    if (typeof IntersectionObserver !== "function") {
      marcar();
      return;
    }
    const observador = new IntersectionObserver((entradas) => {
      if (!entradas.some((e) => e.isIntersecting && e.intersectionRatio >= 0.5)) return;
      marcar();
      observador.disconnect();
    }, { threshold: 0.5 });
    observador.observe(el);
    return () => observador.disconnect();
  }, [listo, claveGuia]);

  const tema = temaPorId(datos?.tema);
  const actividades: [string, () => void][] = tema
    ? [
        [`Practicar «${tema.nombre}» paso a paso`, () => onPracticar(tema)],
        [`Quiz de «${tema.nombre}»`, () => onQuiz(tema.id)],
      ]
    : [["Practicar un tema paso a paso, con preguntas guiadas", () => onPracticar("elegir")]];
  const filas: [string, string[]][] = datos ? [
    ["Hoy", datos.hoy],
    ["Próxima evaluación", datos.evaluacion ? [datos.evaluacion] : []],
    ["Esta semana", datos.semana],
  ] : [];

  return (
    <section className="pluma-welcome" aria-labelledby="pluma-welcome-title">
      <div className="pluma-welcome-intro">
        <span className="pluma-welcome-icon"><AvatarEduka /></span>
        <div className="pluma-welcome-copy">
          <h2 id="pluma-welcome-title">¿Qué quieres entender hoy?</h2>
          <p>Pregunta sobre Nivelación en Lenguaje. EDÜKA responde con el material del curso.</p>
          <div className="pluma-welcome-institucional">
            <LogoUpHorizontal tono="claro" className="pluma-welcome-up-logo" />
            <span className="pluma-welcome-up-sep" aria-hidden="true" />
            <span className="pluma-welcome-up-nota">Material del curso</span>
          </div>
        </div>
      </div>
      {datos && (
        <section className="pluma-semana" aria-labelledby="pluma-semana-titulo">
          <h3 id="pluma-semana-titulo">{datos.titulo}</h3>
          <dl>
            {filas.filter(([, valores]) => valores.length).map(([nombre, valores]) => (
              <div key={nombre}>
                <dt>{nombre}</dt>
                {valores.map((valor) => <dd key={valor}>{valor}</dd>)}
              </div>
            ))}
          </dl>
        </section>
      )}
      <details ref={guia} className="pluma-guia">
        <summary>¿Qué puedes hacer en EDÜKA?</summary>
        <ul>
          <li><strong>Chat:</strong> pregunta una duda o adjunta tu texto, y recibe una explicación con el material del curso.</li>
          <li><strong>Practicar:</strong> resuelve un tema paso a paso, con pistas cuando te trabas.</li>
          <li><strong>Quiz:</strong> ponte a prueba con ejercicios del curso y mira tu puntaje al entregar.</li>
        </ul>
      </details>
      <div className="pluma-suggestions" role="group" aria-label="Sugerencias">
        {(datos?.preguntas ?? []).map((pregunta) => (
          <button key={pregunta} type="button" onClick={() => onPick(pregunta)}>
            {pregunta}
            <span aria-hidden="true">↗</span>
          </button>
        ))}
        {actividades.map(([texto, abrir]) => (
          <button key={texto} type="button" onClick={abrir}>
            {texto}
            <span aria-hidden="true">↗</span>
          </button>
        ))}
      </div>
    </section>
  );
}
