import { redirect } from "next/navigation";
import { Aviso, Pagina } from "@/components/desarrollador/Vistas";
import RevisarPrueba from "@/components/docente/RevisarPrueba";
import { Sala } from "@/components/docente/Sala";
import { esEquipo, nombresOcultos } from "@/lib/desarrollador-datos";
import { seleccionarSeccion } from "@/lib/docente-secciones";
import { leerSeccionesEquipo } from "@/lib/leer-sala";
import { leerContenido } from "@/lib/prueba-revision-servidor";

type Busqueda = { vista?: string; seccion?: string | string[]; alumno?: string; periodo?: string };

/** La sala de cualquier docente, solo para mirar. Se lee con la clave del servidor: nada antes de `esEquipo()`. */
export default async function SalaParaElEquipo({ searchParams }: { searchParams: Promise<Busqueda> }) {
  if (!(await esEquipo())) redirect("/");
  if (await nombresOcultos()) return <Pagina><Aviso texto="Esta página muestra nombres y códigos. Pulsa «Mostrar nombres» para verla." /></Pagina>;
  const { seccion: solicitada, vista, alumno, periodo } = await searchParams;
  // La revisión de la prueba tal como la ve la docente, solo para mirar: lo que se marca no se guarda.
  if (vista === "prueba") return <RevisarPrueba contenido={await leerContenido()} revision={{}} sinGuardar={false} soloMirar />;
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
