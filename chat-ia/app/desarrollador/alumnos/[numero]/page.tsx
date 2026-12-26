import Link from "next/link";
import { redirect } from "next/navigation";
import { Aviso, Encuestado, ERROR, ErroresAlumno, Pagina, PracticasAlumno, PruebasAlumno, QuizzesAlumno, ResumenConversaciones, Tarjeta, Uso } from "@/components/desarrollador/Vistas";
import { nombreAlumno, quienEs, usoPorSemana } from "@/lib/desarrollador";
import { esEquipo, leerAlumno } from "@/lib/desarrollador-datos";

export default async function PaginaAlumno({ params }: { params: Promise<{ numero: string }> }) {
  if (!(await esEquipo())) redirect("/");
  const { numero } = await params;
  const alumno = /^\d{1,9}$/.test(numero) ? await leerAlumno(Number(numero)) : null;
  const visible = alumno && quienEs(alumno);
  const encuestas = alumno?.pruebas.filter(({ encuesta_entregada }) => encuesta_entregada) ?? [];
  return (
    <Pagina>
      <Link href="/desarrollador/alumnos" className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">← Volver a los alumnos</Link>
      {alumno === undefined ? <Aviso error texto={ERROR} /> : !alumno ? <Aviso texto="Este alumno no existe." /> : (
        <>
          <div>
            <h2 className="break-words text-lg font-bold">{nombreAlumno(alumno, visible ? new Map([[alumno.alumno, visible]]) : undefined)}</h2>
            {alumno.correo && alumno.nombre && <p className="break-all text-sm text-[#44608f]">{alumno.correo}</p>}
          </div>
          <Tarjeta titulo="Prueba de entrada"><PruebasAlumno pruebas={alumno.pruebas} /></Tarjeta>
          <Tarjeta titulo="Uso por semana del curso"><Uso semanas={usoPorSemana(alumno.uso)} /></Tarjeta>
          <Tarjeta titulo={`Conversaciones (${alumno.conversaciones.length})`}><ResumenConversaciones filas={alumno.conversaciones} /></Tarjeta>
          <Tarjeta titulo={`Errores que detectó la IA (${alumno.errores.filter(({ validado }) => validado !== false).length})`}><ErroresAlumno filas={alumno.errores} /></Tarjeta>
          <Tarjeta titulo={`Prácticas (${alumno.practicas.length})`}><PracticasAlumno filas={alumno.practicas} /></Tarjeta>
          <Tarjeta titulo={`Quizzes (${alumno.quizzes.length})`}><QuizzesAlumno filas={alumno.quizzes} /></Tarjeta>
          <Tarjeta titulo="Encuesta">
            {encuestas.length === 0 ? <Aviso texto="No la ha entregado." />
              : encuestas.map((prueba) => <Encuestado key={prueba.momento} preguntas={prueba.preguntas} encuesta={prueba.encuesta} />)}
          </Tarjeta>
        </>
      )}
    </Pagina>
  );
}
