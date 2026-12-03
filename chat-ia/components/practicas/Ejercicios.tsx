"use client";

import { memo, useEffect, useRef } from "react";
import { iniciarPracticas } from "./prototipo";
import "./practicas.css";

interface Props {
  onMapa: () => void;
}

// El prototipo mantiene su progreso en los nodos de este componente.
function Ejercicios({ onMapa }: Props) {
  const ejercicio = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (ejercicio.current) iniciarPracticas(ejercicio.current, onMapa);
  }, [onMapa]);

  return (
    <div className="pluma-practicas" ref={ejercicio}>
    <section id="preguntas" className="practica-preguntas" aria-label="Ejercicio de preguntas">
      <div className="progreso"><span id="prog-txt">Pregunta 1 de 3</span><div className="puntos" id="puntos" aria-hidden="true"><span></span><span></span><span></span></div></div>

      <article className="tarjeta" id="tarjeta">
        <p className="etiqueta-fase" id="fase-txt">Pregunta</p>
        <h2 id="q-texto" tabIndex={-1}></h2>
        <button className="enlace" id="btn-reformular" type="button">No entiendo la pregunta</button>
        <p className="alt" id="q-alt" hidden></p>
        <label htmlFor="respuesta" className="sr-only">Tu respuesta</label>
        <textarea id="respuesta" placeholder="Escribe con tus palabras, aunque no estés seguro."></textarea>
        <div id="feedback" aria-live="polite"></div>
        <div className="acciones" id="acciones">
          <button className="btn principal" id="btn-responder" type="button">Responder</button>
          <button className="btn" id="btn-pista" type="button">Pedir ayuda</button>
          <button className="btn" id="btn-nose" type="button">No sé</button>
        </div>
        <div className="acciones" id="acciones-sig" hidden>
          <button className="btn principal" id="btn-siguiente" type="button">Siguiente</button>
        </div>
      </article>

      <div className="ayuda" id="ayuda">
        <div className="ayuda-cab">
          <h2>Ayuda</h2>
          <p>Sube un escalón cuando la pides o cuando la respuesta no avanza.</p>
        </div>
        <ol className="escalera" id="escalera" aria-label="Niveles de ayuda">
          <li><span className="peldano"></span><span className="et">Dónde mirar</span></li>
          <li><span className="peldano"></span><span className="et">Elige la que se parece</span></li>
          <li><span className="peldano"></span><span className="et">Una frase del material</span></li>
          <li><span className="peldano"></span><span className="et">El material completo</span></li>
        </ol>
        <div className="caja-pista" id="caja-pista" hidden aria-live="polite"></div>
      </div>

      <article className="tarjeta" id="resumen" hidden>
        <p className="etiqueta-fase">Tu resumen</p>
        <h2>Ahora explícalo tú: ¿qué es la fotosíntesis?</h2>
        <p className="alt">Usa lo que construiste. Dos o tres frases bastan.</p>
        <label htmlFor="resumen-txt" className="sr-only">Tu resumen</label>
        <textarea id="resumen-txt" placeholder="La fotosíntesis es…"></textarea>
        <div id="resumen-fb" aria-live="polite"></div>
        <div className="acciones">
          <button className="btn principal" id="btn-resumen" type="button">Revisar mi resumen</button>
          <button className="btn" id="btn-ir-mapa" type="button" hidden>Ir al mapa</button>
        </div>
      </article>

      <section className="construido">
        <h2>Lo que ya construiste</h2>
        <ul className="lista-ideas" id="ideas"><li className="vacio">Aquí irán tus respuestas, con tus palabras.</li></ul>
      </section>
    </section>

    <section id="mapa" className="practica-mapa" aria-label="Ejercicio de mapa conceptual">
      <ol className="pasos" id="pasos" aria-label="Pasos del mapa">
        <li>1. Ordena</li><li>2. Conecta</li><li>3. Cruza ramas</li><li>4. Revisa</li>
      </ol>
      <p className="paso" id="paso" aria-live="polite"></p>
      <div className="lienzo" role="region" tabIndex={0} aria-label="Lienzo del mapa"><svg id="svg" viewBox="0 0 760 420" role="img" aria-label="Tu mapa de ideas" /></div>
      <div id="bloque-conectar" hidden>
        <div className="constructor">
          <div><label htmlFor="sel-a">Concepto</label><select id="sel-a"></select></div>
          <div><label htmlFor="enlace">Cómo se relacionan</label><input id="enlace" type="text" maxLength={64} placeholder="por ejemplo, produce" /></div>
          <div><label htmlFor="sel-b">Con este concepto</label><select id="sel-b"></select></div>
          <button className="btn principal" id="btn-agregar" type="button">Agregar al mapa</button>
        </div>
        <div className="por-ubicar" id="por-ubicar"></div>
      </div>
      <div className="acciones" id="bloque-revisar" hidden><button className="btn" id="btn-revisar" type="button">¿Mi mapa responde la pregunta?</button></div>
      <div className="mensaje" id="mapa-msg" aria-live="polite"></div>
      <section className="conexiones" id="conexiones" hidden>
        <h2>Tus conexiones</h2>
        <ul className="lista-con" id="lista-con"></ul>
      </section>
      <div id="bloque-orden">
        <ol className="orden" id="orden"></ol>
        <div className="acciones" id="acciones-orden"><button className="btn principal" id="btn-orden" type="button">Ya los ordené</button></div>
      </div>
    </section>
    </div>
  );
}

export default memo(Ejercicios);
