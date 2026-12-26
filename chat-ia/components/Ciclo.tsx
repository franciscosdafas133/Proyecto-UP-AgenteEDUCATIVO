"use client";

import { Fragment, useState } from "react";
import { cicloDe, type Dia } from "@/lib/ciclo";
import { enPalabras, inicioDe } from "@/lib/inicio";
import { CheckIcon } from "./icons";
import "./ciclo.css";

const nombreDeDia = ({ fecha, estado, sinClase, evaluaciones }: Dia) => [
  enPalabras(fecha),
  ...(estado === "futuro" ? [] : [estado]),
  ...(sinClase ? ["sin clase"] : []),
  ...evaluaciones.map(({ nombre }) => nombre),
].join(", ");

/** `fecha` es la del servidor (AAAA-MM-DD), nunca la del teléfono. */
export default function Ciclo({ fecha }: { fecha: string }) {
  const [abierto, setAbierto] = useState(false);
  // Se guarda con la fecha en que se eligió: si cambia el día con la página abierta, vuelve a mostrarse hoy.
  const [eleccion, setEleccion] = useState<{ fecha: string; dia: string } | null>(null);

  const { titulo, rango, hoy, proxima, semanas } = cicloDe(fecha);
  const dias = semanas.flatMap((semana) => semana.dias);
  const elegido = (eleccion?.fecha === fecha && dias.find((dia) => dia.fecha === eleccion.dia))
    || dias.find((dia) => dia.estado === "hoy")
    || dias.find((dia) => dia.estado === "futuro" && !dia.sinClase)
    || dias.at(-1);

  return (
    <section className="ciclo" aria-labelledby="ciclo-titulo">
      <h2 id="ciclo-titulo" className="ciclo-titulo">{titulo}</h2>
      {rango && <p className="ciclo-rango">{rango}</p>}
      {/* Safari no anuncia como lista la que no lleva viñetas, salvo con role. */}
      <ol className="ciclo-ruta" role="list">
        {semanas.map(({ numero, estado, evaluaciones }) => (
          <li key={numero} data-estado={estado}>
            <span className="sr-only">
              {[`Semana ${numero}`, estado, ...evaluaciones.map(({ nombre }) => nombre)].join(", ")}
            </span>
            <span className="ciclo-punto" aria-hidden="true">
              {estado === "terminada" ? <CheckIcon /> : numero}
            </span>
            {evaluaciones.map(({ nombre, corto }) => (
              <span key={nombre} className="ciclo-prueba" aria-hidden="true">{corto}</span>
            ))}
          </li>
        ))}
      </ol>
      {hoy.length > 0 && <p><strong>Hoy:</strong> {hoy.join(" · ")}</p>}
      {proxima && <p><strong>{proxima.cuando}:</strong> {proxima.que}</p>}
      <button
        type="button"
        className="ciclo-abrir"
        aria-expanded={abierto}
        onClick={() => { setAbierto(!abierto); setEleccion(null); }}
      >
        {abierto ? "Ocultar calendario" : "Ver calendario"} <span aria-hidden="true">{abierto ? "▴" : "▾"}</span>
      </button>
      {abierto && (
        <>
          <div className="ciclo-dias" role="group" aria-label="Calendario del curso">
            {["Lun", "Mar", "Mié", "Jue", "Vie"].map((dia, i) => (
              <span key={dia} aria-hidden="true" style={{ gridColumn: i + 2 }}><strong>{dia}</strong></span>
            ))}
            {semanas.map(({ numero, dias }) => (
              <Fragment key={numero}>
                <span aria-hidden="true" style={{ gridColumn: 1 }}>S{numero}</span>
                {dias.map((dia) => (
                  <button
                    key={dia.fecha}
                    type="button"
                    data-estado={dia.estado}
                    data-sin-clase={dia.sinClase || undefined}
                    data-evaluacion={dia.evaluaciones.length > 0 || undefined}
                    aria-label={nombreDeDia(dia)}
                    aria-pressed={dia === elegido}
                    style={{ gridColumn: dia.columna + 1 }}
                    onClick={() => setEleccion({ fecha, dia: dia.fecha })}
                  >
                    {Number(dia.fecha.slice(-2))}
                    {dia.evaluaciones.map(({ nombre, corto }) => <small key={nombre}>{corto}</small>)}
                  </button>
                ))}
              </Fragment>
            ))}
          </div>
          <p className="ciclo-leyenda" aria-hidden="true">
            <span data-estado="pasado">Pasado</span>
            <span data-estado="hoy">Hoy</span>
            <span data-evaluacion>Evaluación</span>
          </p>
          {elegido && (
            <div className="ciclo-detalle" aria-live="polite">
              <strong>{elegido.estado === "hoy" && "Hoy, "}{enPalabras(elegido.fecha)}</strong>
              <p>{inicioDe(elegido.fecha).hoy.join(" · ")}</p>
            </div>
          )}
        </>
      )}
    </section>
  );
}
