import type { Database } from "@/lib/supabase/database.types";
import { temaPorId } from "@/lib/temas";

type Funciones = Database["public"]["Functions"];
const nombres: Record<string, string> = {
  sintaxis: "Análisis sintáctico", puntuacion: "Puntuación", proposiciones: "Proposiciones",
  conjunciones: "Conjunciones", adjetivos: "Adjetivos", adverbios: "Adverbios",
  normativa: "Corrección normativa", redaccion: "Redacción", texto: "Respuesta escrita", eleccion: "Elección",
  marcar: "Marcar palabras",
};
const clase = "scroll-mt-6 rounded-3xl border border-[#d4e1f7] bg-white p-6";

export function PanelQuizzes({ filas }: { filas: Funciones["quiz_practico_docente"]["Returns"] }) {
  return <section className={clase} aria-labelledby="metricas-quizzes">
    <h2 id="metricas-quizzes" className="text-lg font-bold">Quizzes prácticos</h2>
    {!filas.length ? <p className="mt-2 text-sm text-[#44608f]">Aún no hay quizzes entregados.</p> :
      <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm">
        <thead><tr>{["Tema", "Formato", "Tipo de error", "Respuestas", "Con error", "Puntos obtenidos"].map((t) =>
          <th key={t} scope="col" className="p-2">{t}</th>)}</tr></thead>
        <tbody>{filas.map((fila) => <tr className="border-t border-[#e0e9fa]" key={`${fila.tema}:${fila.formato}:${fila.tipo_error}`}>
          <td className="p-2">{temaPorId(fila.tema)?.nombre ?? fila.tema}</td>
          <td className="p-2">{nombres[fila.formato] ?? fila.formato}</td><td className="p-2">{fila.tipo_error}</td>
          <td className="p-2 tabular-nums">{fila.respuestas}</td><td className="p-2 tabular-nums">{fila.con_error}</td>
          <td className="p-2 tabular-nums">{Math.round(fila.puntos * 100) / 100} / {Math.round(fila.maximo * 100) / 100}</td>
        </tr>)}</tbody>
      </table></div>}
  </section>;
}

export function PanelFotos({ filas, errores }: {
  filas: Funciones["fotos_docente"]["Returns"]; errores: Funciones["foto_errores_docente"]["Returns"];
}) {
  const cantidades = new Map(filas.map(({ estado, total }) => [estado, total]));
  const indicadores = [
    ["Páginas subidas", filas.reduce((total, fila) => total + fila.total, 0)],
    ["Leídas a la primera", cantidades.get("primera") ?? 0],
    ["Lectura corregida", cantidades.get("corregida") ?? 0],
    ["Ilegibles", cantidades.get("ilegible") ?? 0],
    ["Sin confirmación", cantidades.get("pendiente") ?? 0],
  ] as const;
  return <section className={clase} aria-labelledby="metricas-fotos">
    <h2 id="metricas-fotos" className="text-lg font-bold">Textos manuscritos</h2>
    <p className="text-sm text-[#44608f]">Últimos 7 días.</p>
    <dl className="my-4 flex flex-wrap gap-4">{indicadores.map(([nombre, total]) => <div
      className="rounded-xl bg-[#eef3fc] px-3 py-2" key={nombre}>
      <dt className="text-sm text-[#44608f]">{nombre}</dt><dd className="text-lg font-bold tabular-nums">{total}</dd>
    </div>)}</dl>
    {errores.length > 0 && <div className="overflow-x-auto"><table className="w-full text-left text-sm">
      <thead><tr><th scope="col" className="p-2">Tema</th><th scope="col" className="p-2">Tipo de error</th>
        <th scope="col" className="p-2">Errores</th></tr></thead>
      <tbody>{errores.map((fila) => <tr className="border-t border-[#e0e9fa]" key={`${fila.tema}:${fila.tipo}`}>
        <td className="p-2">{temaPorId(fila.tema)?.nombre ?? fila.tema}</td><td className="p-2">{fila.tipo}</td>
        <td className="p-2 tabular-nums">{fila.total}</td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}
