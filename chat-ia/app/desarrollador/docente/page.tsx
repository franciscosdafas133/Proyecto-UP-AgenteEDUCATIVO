import { redirect } from "next/navigation";
import { Sala } from "@/components/docente/Sala";
import { esEquipo } from "@/lib/desarrollador-datos";
import { seleccionarSeccion } from "@/lib/docente-secciones";
import { leerSeccionesEquipo } from "@/lib/leer-sala";

type Busqueda = { vista?: string; seccion?: string | string[]; alumno?: string; periodo?: string };

/** La sala de cualquier docente, solo para mirar. Se lee con la clave del servidor: nada antes de `esEquipo()`. */
export default async function SalaParaElEquipo({ searchParams }: { searchParams: Promise<Busqueda> }) {
  if (!(await esEquipo())) redirect("/");
  const { seccion: solicitada, vista, alumno, periodo } = await searchParams;
  const { error, filas } = await leerSeccionesEquipo();
  const seccion = seleccionarSeccion(solicitada, filas);
  return (
    <Sala
      ruta="/desarrollador/docente"
      docente={filas.find(({ id }) => id === seccion)?.docente}
      // Sin la docente: el selector lleva esta lista al navegador.
      secciones={filas.map(({ id, nombre }) => ({ id, nombre }))}
      errorSecciones={error}
      seccion={seccion}
      busqueda={{ vista, alumno, periodo }}
    />
  );
}
