import Link from "next/link";
import { redirect } from "next/navigation";
import { Aviso } from "@/components/desarrollador/Vistas";
import { Alumno, Alumnos, ComoVa, FaltanClaves, PorRevisar, Resultados } from "@/components/diagnostico/Vistas";
import { esEquipo } from "@/lib/desarrollador-datos";
import { corregir } from "@/lib/diagnostico";
import { leerDiagnostico, MOMENTOS, type Momento } from "@/lib/diagnostico-datos";

const CLAVES = ["momento", "ensayos", "vista", "forma", "alumno"] as const;
type Parametros = Partial<Record<(typeof CLAVES)[number], string>>;

function enlace(base: Parametros, cambios: Parametros = {}) {
  const query = new URLSearchParams(Object.entries({ ...base, ...cambios }).filter(([, valor]) => valor));
  return query.size ? `/desarrollador/diagnostico?${query}` : "/desarrollador/diagnostico";
}

function Opciones({ nombre, opciones, activa }: { nombre: string; opciones: [texto: string, valor: string | undefined, destino: string][]; activa: string | undefined }) {
  return (
    <nav aria-label={nombre} className="flex flex-wrap gap-2 text-sm">
      {opciones.map(([texto, valor, destino]) => (
        <Link key={texto} href={destino} aria-current={valor === activa ? "true" : undefined}
          className={`inline-flex min-h-11 items-center rounded-full px-4 font-semibold ${valor === activa ? "bg-[#0e1f45] text-white" : "border border-[#d4e1f7] bg-white hover:border-[#0061ff]"}`}>
          {texto}
        </Link>
      ))}
    </nav>
  );
}

export default async function Diagnostico({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  if (!(await esEquipo())) redirect("/");
  const crudos = await searchParams;
  const p: Parametros = Object.fromEntries(CLAVES.flatMap((clave) => typeof crudos[clave] === "string" ? [[clave, crudos[clave]]] : []));
  const momento: Momento = p.momento === "salida" ? "salida" : "entrada";
  return (
    <div className="min-h-dvh bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <div className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold">{MOMENTOS[momento]}</h1>
          <Opciones nombre="Prueba" activa={momento}
            opciones={[["Entrada", "entrada", enlace({})], ["Salida", "salida", enlace({ momento: "salida" })]]} />
        </div>
        <Contenido p={p} momento={momento} />
      </div>
    </div>
  );
}

async function Contenido({ p, momento }: { p: Parametros; momento: Momento }) {
  const { error, datos } = await leerDiagnostico(momento);
  if (error) return <Aviso error texto="No se pudieron leer estos datos. No significa que no haya: falló la lectura. Recarga la página." />;
  if (!datos) return <Aviso texto={`Todavía no se ha cargado la ${MOMENTOS[momento].toLowerCase()}.`} />;

  // Los ensayos del equipo se miran aparte: nunca se suman a los de los alumnos.
  const ensayos = p.ensayos === "1";
  const pruebas = datos.personas.filter((persona) => persona.ensayo === ensayos)
    .map((persona) => ({ persona, correccion: persona.intento && corregir(persona.intento, datos.formas) }));
  // Las formas sin claves, y también una versión que alguien dio y que no es la que está cargada.
  const sinClaves = [...new Set([
    ...datos.formas.filter(({ claves }) => !claves).map(({ forma, version }) => `la forma ${forma} (versión ${version})`),
    ...pruebas.flatMap(({ persona: { intento }, correccion }) => intento?.entregado && !correccion ? [`la forma ${intento.forma} (versión ${intento.version})`] : []),
  ])];
  const base: Parametros = { momento: momento === "salida" ? momento : undefined, ensayos: ensayos ? "1" : undefined };
  const falta = sinClaves.length > 0 && <FaltanClaves momento={momento} formas={sinClaves} />;

  if (p.alumno) {
    const prueba = pruebas.find(({ persona }) => persona.intento?.id === p.alumno);
    return (
      <>
        <Link href={enlace(base, { vista: "alumnos" })} className="inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline">← Volver a los alumnos</Link>
        {falta}
        {prueba ? <Alumno prueba={prueba} formas={datos.formas} /> : <Aviso texto="Esta prueba no existe o se borró." />}
      </>
    );
  }

  const vista = p.vista === "alumnos" || p.vista === "revisar" ? p.vista : undefined;
  const forma = p.forma === "A" || p.forma === "B" ? p.forma : undefined;
  const deForma = pruebas.filter(({ persona }) => !forma || persona.intento?.forma === forma);
  const porRevisar = pruebas.reduce((total, { correccion }) => total + (correccion?.porRevisar ?? 0), 0);
  const verAlumno = (alumno: string) => enlace(base, { alumno });
  return (
    <>
      <Opciones nombre="Cuentas" activa={base.ensayos}
        opciones={[["Alumnos", undefined, enlace(base, { ensayos: undefined, vista })], ["Ensayos del equipo", "1", enlace(base, { ensayos: "1", vista })]]} />
      <Opciones nombre="Vistas" activa={vista} opciones={[
        ["Resumen", undefined, enlace(base)], ["Uno por uno", "alumnos", enlace(base, { vista: "alumnos" })],
        [`Por revisar (${porRevisar})`, "revisar", enlace(base, { vista: "revisar" })],
      ]} />
      {falta}
      {vista === "alumnos" ? (pruebas.length > 0 ? <Alumnos pruebas={pruebas} formas={datos.formas} enlace={verAlumno} /> : <Aviso texto="No hay nadie aquí." />)
        : vista === "revisar" ? <PorRevisar pruebas={pruebas} formas={datos.formas} enlace={verAlumno} /> : (
          <>
            <ComoVa personas={pruebas.map(({ persona }) => persona)} activa={datos.activa} />
            <Opciones nombre="Formas" activa={forma} opciones={[
              ["Las dos formas", undefined, enlace(base)], ["Forma A", "A", enlace(base, { forma: "A" })], ["Forma B", "B", enlace(base, { forma: "B" })],
            ]} />
            <Resultados pruebas={deForma} formas={datos.formas.filter((f) => !forma || f.forma === forma)} />
          </>
        )}
    </>
  );
}
