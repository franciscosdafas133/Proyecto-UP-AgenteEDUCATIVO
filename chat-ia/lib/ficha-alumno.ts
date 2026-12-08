import { consultas, leerPruebas, type Consulta, type Fallo, type FilaPrueba, type FilaTurno } from "./panel";
import { armarPractica, type FilaEvento, type PanelPractica } from "./practica-panel";

const DIA = 24 * 60 * 60 * 1000;

export type ConteoTema = { id: string; nombre: string; preguntas: number; respuestas: number; aciertos: number; tasa: number | null };

export type Ficha = {
  correo: string;
  encontrado: boolean;
  preguntas: Consulta[];
  temas: ConteoTema[];
  fallos: Fallo[];
  respuestas: number;
  aciertos: number;
  tasa: number | null;
  errores: Consulta[];
  descartados: Consulta[];
  pistas: number;
  soluciones: number;
  sinSoporte: number;
  utiles: number;
  noUtiles: number;
  ultimo: string;
  sesionReciente: string;
};

function cabe(fecha: string, desde: number | null, ahora: number) {
  const tiempo = new Date(fecha).getTime();
  return Number.isFinite(tiempo) && (desde === null || tiempo >= desde) && tiempo <= ahora + DIA;
}

export function armarFicha(
  turnosEntrada: FilaTurno[],
  pruebasEntrada: FilaPrueba[],
  correo: string,
  opciones: { incluirDemo?: boolean; ahora?: Date; ventanaDias?: number } = {},
): Ficha {
  const ahora = (opciones.ahora ?? new Date()).getTime();
  const desde = typeof opciones.ventanaDias === "number" ? ahora - opciones.ventanaDias * DIA : null;
  const turnos = (opciones.incluirDemo ? turnosEntrada : turnosEntrada.filter((t) => !t.de_demo))
    .filter((t) => desde === null || cabe(t.creado, desde, ahora));
  const pruebasFilas = opciones.incluirDemo ? pruebasEntrada : pruebasEntrada.filter((p) => !p.de_demo);
  const clave = correo.trim().toLowerCase();
  const preguntas = consultas(turnos)
    .filter((consulta) => consulta.alumno.trim().toLowerCase() === clave)
    .sort((a, b) => b.creado.localeCompare(a.creado));
  const hechas = leerPruebas(pruebasFilas).practicas.filter((practica) => {
    if (practica.alumno.trim().toLowerCase() !== clave) return false;
    if (desde === null) return true;
    return practica.fecha !== null && cabe(practica.fecha, desde, ahora);
  });

  const temas = new Map<string, ConteoTema>();
  const temaDe = (id: string, nombre: string) => {
    const fila = temas.get(id) ?? { id, nombre, preguntas: 0, respuestas: 0, aciertos: 0, tasa: null };
    temas.set(id, fila);
    return fila;
  };
  for (const consulta of preguntas) {
    temaDe(consulta.tema.id, consulta.tema.nombre).preguntas += 1;
  }
  for (const practica of hechas) {
    const fila = temaDe(practica.tema.id, practica.tema.nombre);
    fila.respuestas += practica.respuestas;
    fila.aciertos += practica.aciertos;
  }
  const respuestas = hechas.reduce((suma, practica) => suma + practica.respuestas, 0);
  const aciertos = hechas.reduce((suma, practica) => suma + practica.aciertos, 0);
  let ultimo = "";
  let sesionReciente = "";
  const marcar = (fecha: string | null, sesion: string) => {
    if (fecha && fecha > ultimo) {
      ultimo = fecha;
      sesionReciente = sesion;
    }
  };
  for (const consulta of preguntas) marcar(consulta.creado, consulta.sesionId);
  for (const practica of hechas) marcar(practica.fecha, practica.sesionId);

  return {
    correo,
    encontrado: preguntas.length > 0 || hechas.some((practica) => practica.respuestas > 0),
    preguntas,
    temas: [...temas.values()]
      .map((fila) => ({ ...fila, tasa: fila.respuestas > 0 ? fila.aciertos / fila.respuestas : null }))
      .sort((a, b) => b.preguntas + b.respuestas - (a.preguntas + a.respuestas) || a.nombre.localeCompare(b.nombre, "es")),
    fallos: hechas.flatMap((practica) => practica.fallos),
    respuestas,
    aciertos,
    tasa: respuestas > 0 ? aciertos / respuestas : null,
    errores: preguntas.filter((consulta) => consulta.tipoError && consulta.validado !== false),
    descartados: preguntas.filter((consulta) => consulta.tipoError && consulta.validado === false),
    pistas: preguntas.filter((consulta) => consulta.politica === "pista").length,
    soluciones: preguntas.filter((consulta) => consulta.politica === "explicar_solucion").length,
    sinSoporte: preguntas.filter((consulta) => consulta.sinSoporte).length,
    utiles: preguntas.filter((consulta) => consulta.valoracion === 1).length,
    noUtiles: preguntas.filter((consulta) => consulta.valoracion === -1).length,
    ultimo,
    sesionReciente,
  };
}

export function pasoDeAlumno(filas: FilaEvento[], correo: string, incluirDemo = false): PanelPractica {
  const clave = correo.trim().toLowerCase();
  return armarPractica(filas.filter((fila) => fila.alumno.trim().toLowerCase() === clave), { incluirDemo });
}
