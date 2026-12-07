import {
  mensajeModulo,
  resumirFotos,
  type FilaQuizVista,
} from "@/lib/metricas-panel";
import { temaPorId } from "@/lib/temas";

const nombres: Record<string, string> = {
  sintaxis: "Análisis sintáctico", puntuacion: "Puntuación", proposiciones: "Proposiciones",
  conjunciones: "Conjunciones", adjetivos: "Adjetivos", adverbios: "Adverbios",
  normativa: "Corrección normativa", redaccion: "Redacción", texto: "Respuesta escrita", eleccion: "Elección",
  marcar: "Marcar palabras",
};
const clase = "scroll-mt-6 rounded-3xl border border-[#d4e1f7] bg-white p-6";

function Aviso({ tipo, texto }: { tipo: "error" | "vacio"; texto: string }) {
  const tono = tipo === "error" ? "border-[#fdba74] bg-[#fff7ed] text-[#9a3412]" : "border-transparent bg-[#f5f8ff] text-[#44608f]";
  return <p className={`mt-3 rounded-2xl border px-4 py-6 text-center text-sm ${tono}`} role={tipo === "error" ? "alert" : undefined}>{texto}</p>;
}

export function PanelQuizzes({ error, filas, nota, detalle }: {
  error: boolean;
  filas: FilaQuizVista[];
  nota: string;
  detalle: boolean;
}) {
  const aviso = mensajeModulo("los quizzes prácticos", error, filas.length, "Aún no hay quizzes entregados.");
  return <section className={clase} aria-labelledby="metricas-quizzes">
    <h2 id="metricas-quizzes" className="text-lg font-bold">Quizzes prácticos</h2>
    <p className="mt-1 text-sm text-[#44608f]">{nota}</p>
    {aviso.tipo !== "datos" ? <Aviso tipo={aviso.tipo} texto={aviso.texto} /> : (
      <>
        <p className="mt-2 text-sm text-[#44608f]">
          {detalle
            ? "La categoría es la del ítem, según su tema. Con descuento cuenta solo respuestas con puntaje menor al máximo; las omitidas van aparte."
            : "Esta lectura es anterior a la migración de métricas: el puntaje parcial o cero mezcla omisiones y descuentos, y no se muestra como «con error»."}
        </p>
        <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm">
          <thead><tr>{[
            "Tema", "Formato", "Categoría del ítem", "Presentados", "Respondidos", "Omitidos",
            detalle ? "Con descuento" : "Puntaje parcial o cero", "Puntos obtenidos",
          ].map((titulo) => <th key={titulo} scope="col" className="p-2">{titulo}</th>)}</tr></thead>
          <tbody>{filas.map((fila) => <tr className="border-t border-[#e0e9fa]" key={`${fila.tema}:${fila.formato}:${fila.categoria}`}>
            <td className="p-2">{temaPorId(fila.tema)?.nombre ?? fila.tema}</td>
            <td className="p-2">{nombres[fila.formato] ?? fila.formato}</td>
            <td className="p-2" title="Categoría prevista por el tema del ítem, no un error observado.">{fila.categoria}</td>
            <td className="p-2 tabular-nums">{fila.presentados}</td>
            <td className="p-2 tabular-nums">{fila.respondidos ?? "—"}</td>
            <td className="p-2 tabular-nums">{fila.omitidos ?? "—"}</td>
            <td className="p-2 tabular-nums">{detalle ? fila.conDescuento : fila.mezcla}</td>
            <td className="p-2 tabular-nums">{Math.round(fila.puntos * 100) / 100} / {Math.round(fila.maximo * 100) / 100}</td>
          </tr>)}</tbody>
        </table></div>
      </>
    )}
  </section>;
}

export function PanelFotos({ error, errorDetalle, filas, errores, nota }: {
  error: boolean;
  errorDetalle: boolean;
  filas: { estado: string; total: number }[];
  errores: { tema: string; tipo: string; total: number }[];
  nota: string;
}) {
  const resumen = resumirFotos(filas);
  const aviso = mensajeModulo("las fotos", error, resumen.subidas + resumen.falloLectura, "Aún no hay páginas en estos 7 días.");
  const indicadores = [
    ["Páginas subidas", resumen.subidas],
    ["Leídas a la primera", resumen.primera],
    ["Lectura corregida", resumen.corregida],
    ["Ilegibles", resumen.ilegible],
    ["Pendiente de confirmación", resumen.pendienteConfirmacion],
    ["Fallo de lectura", resumen.falloLectura],
  ] as const;
  return <section className={clase} aria-labelledby="metricas-fotos">
    <h2 id="metricas-fotos" className="text-lg font-bold">Textos manuscritos</h2>
    <p className="text-sm text-[#44608f]">{nota} El fallo de lectura no cuenta como página subida ni como pendiente de confirmación.</p>
    {aviso.tipo !== "datos" ? <Aviso tipo={aviso.tipo} texto={aviso.texto} /> : (
      <>
        <dl className="my-4 flex flex-wrap gap-4">{indicadores.map(([nombre, total]) => <div
          className="rounded-xl bg-[#eef3fc] px-3 py-2" key={nombre}>
          <dt className="text-sm text-[#44608f]">{nombre}</dt><dd className="text-lg font-bold tabular-nums">{total}</dd>
        </div>)}</dl>
        {errorDetalle && <Aviso tipo="error" texto={mensajeModulo("el detalle de errores de las fotos", true, 0, "").texto} />}
        {!errorDetalle && errores.length > 0 && <div className="overflow-x-auto"><table className="w-full text-left text-sm">
          <thead><tr><th scope="col" className="p-2">Tema</th><th scope="col" className="p-2">Tipo de error</th>
            <th scope="col" className="p-2">Errores</th></tr></thead>
          <tbody>{errores.map((fila) => <tr className="border-t border-[#e0e9fa]" key={`${fila.tema}:${fila.tipo}`}>
            <td className="p-2">{temaPorId(fila.tema)?.nombre ?? fila.tema}</td><td className="p-2">{fila.tipo}</td>
            <td className="p-2 tabular-nums">{fila.total}</td>
          </tr>)}</tbody>
        </table></div>}
      </>
    )}
  </section>;
}
