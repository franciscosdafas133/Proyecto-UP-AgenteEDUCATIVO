import Link from "next/link";
import { redirect } from "next/navigation";
import { Alumnos } from "@/components/desarrollador/Alumnos";
import { Aviso, cuando, cuantos, ERROR, Pagina, Pastillas, Quienes, Tarjeta } from "@/components/desarrollador/Vistas";
import { escribieron, nombreAlumno, PERIODOS, quienEs, type FilaAlumno } from "@/lib/desarrollador";
import { esEquipo, leerAlumnos, leerNombres, nombresOcultos } from "@/lib/desarrollador-datos";

const BASE = "/desarrollador/alumnos";

const conteos = (fila: FilaAlumno) => [
  cuantos(fila.conversaciones, "conversación", "conversaciones"), cuantos(fila.mensajes, "mensaje", "mensajes"),
  cuantos(fila.practicas, "práctica", "prácticas"), cuantos(fila.quizzes, "quiz", "quizzes"), cuantos(fila.errores, "error detectado", "errores detectados"),
].join(" · ");

export default async function PaginaAlumnos({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  if (!(await esEquipo())) redirect("/");
  const { ensayos: valor, escribio } = await searchParams;
  const ensayos = valor === "1";
  const periodo = typeof escribio === "string" && escribio in PERIODOS ? escribio : "";
  const [todos, nombres, ocultos] = await Promise.all([leerAlumnos(), leerNombres(), nombresOcultos()]);
  const suyos = (todos ?? []).filter((fila) => fila.ensayo === ensayos);
  const filas = periodo ? escribieron(suyos, periodo) : suyos;
  const enlace = (nuevo: string) => {
    const query = new URLSearchParams([...(ensayos ? [["ensayos", "1"]] : []), ...(nuevo ? [["escribio", nuevo]] : [])]);
    return query.size ? `${BASE}?${query}` : BASE;
  };
  return (
    <Pagina>
      <Quienes ensayos={ensayos} alumnos={BASE} pruebas={`${BASE}?ensayos=1`} />
      <Tarjeta titulo="Alumnos" ayuda="Quien tuvo actividad más reciente va primero. También sale quien todavía no hace nada.">
        <Pastillas nombre="Quién escribió" opciones={[["", "Todos"], ...Object.entries(PERIODOS)].map(([clave, texto]) =>
          ({ texto, href: enlace(clave), activa: clave === periodo }))} />
        <div className="mt-4">
          {!todos ? <Aviso error texto={ERROR} />
            : filas.length === 0 ? <Aviso texto={periodo ? "Nadie escribió en ese tiempo." : "Todavía no hay cuentas."} />
              : (
                <Alumnos key={String(ocultos)} ensayos={ensayos} ocultos={ocultos} filas={filas.map((fila, i) => ({
                  clave: fila.alumno === null ? fila.correo ?? `lista-${i}` : String(fila.alumno),
                  nombre: fila.alumno === null ? quienEs(fila) ?? "Alumno en la lista" : nombreAlumno({ alumno: fila.alumno }, nombres),
                  correo: fila.correo,
                  href: fila.alumno === null ? null : `${BASE}/${fila.alumno}`,
                  actividad: fila.alumno === null ? "Todavía no entra a EDÜKA" : fila.ultima ? cuando(fila.ultima) : "Sin actividad",
                  conteos: fila.alumno === null ? null : conteos(fila),
                }))} />
              )}
        </div>
        {periodo && <Link href={enlace("")} className="mt-3 inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">Ver todos</Link>}
      </Tarjeta>
    </Pagina>
  );
}
