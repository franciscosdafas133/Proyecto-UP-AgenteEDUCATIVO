import { presentar, type Directorio } from "@/lib/alias";
import { Desplegable } from "@/components/docente/Desplegable";
import { Identidad } from "@/components/docente/Identidad";
import type { PanelPractica as Datos } from "@/lib/practica-panel";

function pct(parte: number, total: number) {
  return total ? `${Math.round((parte / total) * 100)} %` : "—";
}

// Práctica paso a paso (método socrático): qué temas practican y cuánta ayuda necesitan.
export function PanelPractica({ datos, nota, directorio, enlaceAlumno }: {
  datos: Datos;
  nota?: string;
  directorio: Directorio;
  enlaceAlumno: (codigo: string) => string;
}) {
  return (
    <Desplegable
      id="practica"
      titulo="Práctica paso a paso"
      ayuda={`Preguntas guiadas por tema. Resueltas: preguntas que el alumno resolvió sin ver la respuesta, con o sin pistas. Comprobadas: además resolvió un caso parecido, que es opcional. Con material: necesitó ver la respuesta (ayuda 4). Llegar ahí sin intentar antes es una señal de abuso de pistas.${nota ? ` ${nota}` : ""}`}
    >
      {datos.practicas === 0 ? (
        <p className="mt-5 rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">
          Todavía nadie practicó paso a paso. Se registra desde esta versión.
        </p>
      ) : (
        <div className="mt-5 space-y-5">
          <p className="text-sm">
            <b className="tabular-nums">{datos.practicas}</b> prácticas de <b className="tabular-nums">{datos.alumnos}</b> alumnos;
            terminadas: <b className="tabular-nums">{pct(datos.terminadas, datos.practicas)}</b>.
            {datos.revelaciones > 0 && (
              <span className="ml-1 font-semibold text-[#b45309]">
                Pluma mostró la respuesta antes de tiempo {datos.revelaciones} {datos.revelaciones === 1 ? "vez" : "veces"}: revisa el banco del tema.
              </span>
            )}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-[11px] uppercase tracking-[0.12em] text-[#44608f]">
                <tr>
                  <th className="py-2 pr-3">Tema</th>
                  <th className="py-2 pr-3 text-right">Prácticas</th>
                  <th className="py-2 pr-3 text-right" title="Resueltas sin ver la respuesta, con o sin pistas">Resueltas</th>
                  <th className="py-2 pr-3 text-right" title="Además resolvió el caso parecido (opcional)">Comprobadas</th>
                  <th className="py-2 pr-3 text-right">Con material</th>
                  <th className="py-2 pr-3 text-right" title="Nivel de ayuda medio por pregunta resuelta (0 a 4)">Ayuda media</th>
                  <th className="py-2 pr-3 text-right" title="Pidió ver el material sin escribir un intento">Sin intentar</th>
                  <th className="py-2 text-right" title="Respuestas con una confusión frecuente">Confusiones</th>
                </tr>
              </thead>
              <tbody>
                {datos.temas.map((t) => (
                  <tr key={t.id} className="border-t border-[#eef3fc]">
                    <td className="py-2 pr-3 font-semibold">{t.nombre}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{t.practicas}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{t.resueltas}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{t.comprobadas}</td>
                    <td className={`py-2 pr-3 text-right tabular-nums ${t.conMaterial > t.resueltas ? "font-semibold text-[#b45309]" : ""}`}>{t.conMaterial}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{t.nivelMedio === null ? "—" : t.nivelMedio.toFixed(1)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{t.ayudaSinIntento}</td>
                    <td className="py-2 text-right tabular-nums">{t.errores}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {datos.alumnosAyuda.length > 0 && (
            <div>
              <p className="text-sm font-semibold">Piden el material sin intentar o llegan al último recurso</p>
              <ul className="mt-2 space-y-1 text-sm">
                {datos.alumnosAyuda.slice(0, 5).map((a, indice) => {
                  const identidad = presentar(directorio, a.alumno);
                  return (
                  <li key={identidad.codigo || `ayuda-${indice}`} className="flex items-center justify-between gap-3">
                    <Identidad nombre={identidad.nombre} codigo={identidad.codigo} href={identidad.codigo ? enlaceAlumno(identidad.codigo) : undefined} />
                    <span className="shrink-0 tabular-nums text-[#44608f]">{a.sinIntento} sin intentar · {a.ultimoRecurso} último recurso</span>
                  </li>
                  );
                })}
              </ul>
            </div>
          )}
          {datos.respuestas > 0 && (
            <p className="text-xs text-[#44608f]">
              Clasificó las respuestas: la IA {pct(datos.porClasificador.llm ?? 0, datos.respuestas)}, palabras clave (respaldo) {pct(datos.porClasificador.palabras ?? 0, datos.respuestas)},
              reglas fijas {pct(datos.porClasificador.regla ?? 0, datos.respuestas)}. La clasificación de la IA aún no está validada contra un docente.
            </p>
          )}
        </div>
      )}
    </Desplegable>
  );
}
