import { Identidad } from "@/components/docente/Identidad";
import { presentar, type Directorio } from "@/lib/alias";
import type { Panel } from "@/lib/panel";
import type { PanelPractica } from "@/lib/practica-panel";
import { alumnosApoyo } from "@/lib/resumen-docente";

export function AlumnosApoyo({ datos, practica, directorio, enlaceAlumno }: {
  datos: Panel;
  practica: PanelPractica | null;
  directorio: Directorio;
  enlaceAlumno: (id: string) => string;
}) {
  const apoyo = alumnosApoyo(datos, practica);
  return (
    <section className="rounded-3xl border border-[#d4e1f7] bg-white p-6">
      <h2 className="text-lg font-bold">Alumnos que necesitan apoyo</h2>
      {apoyo.length === 0 ? (
        <p className="mt-4 rounded-2xl bg-[#f5f8ff] px-4 py-6 text-center text-sm text-[#44608f]">Nadie necesita apoyo por ahora.</p>
      ) : (
        <ul className="mt-4 grid gap-2.5 lg:grid-cols-2">
          {apoyo.map((fila, indice) => {
            const identidad = presentar(directorio, fila.alumno);
            return (
              // La clave viaja en el HTML: nunca el correo.
              <li key={identidad.id || `apoyo-${indice}`} className="flex items-center justify-between gap-3 rounded-2xl bg-[#f5f8ff] px-4 py-3">
                <div className="min-w-0 text-sm">
                  <Identidad {...identidad} href={identidad.id ? enlaceAlumno(identidad.id) : undefined} />
                  <p className="text-xs text-[#44608f]">{fila.detalle}</p>
                </div>
                <span className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-semibold ${fila.motivo === "apoyo" ? "bg-[#fde3e0] text-[#a5281b]" : "bg-[#fff1d6] text-[#8a5a00]"}`}>
                  {fila.motivo === "apoyo" ? "Necesita apoyo" : "Abusa de pistas"}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
