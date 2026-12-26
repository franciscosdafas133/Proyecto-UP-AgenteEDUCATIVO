import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import FormSalir from "@/components/FormSalir";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import { ProveedorFecha, SelectorFecha } from "@/components/pruebas/FechaPrueba";
import FormCuenta from "@/components/pruebas/FormCuenta";
import QuitarBoton from "@/components/pruebas/QuitarBoton";
import Reiniciar from "@/components/pruebas/Reiniciar";
import { obtenerPerfil } from "@/lib/perfil";
import { paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import { lugarDe, modoPrueba, porConversacion, SALA, type Simulado } from "@/lib/probador";
import { accesoPruebas, leerHiloSimulado, leerSimulados } from "@/lib/probador-servidor";

export const metadata: Metadata = { title: "Pruebas · EDÜKA" };

const fecha = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });
const cuantos = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`;
const AVISOS: Record<string, string> = {
  listo: "Listo: se borró todo y puedes empezar de nuevo.",
  reiniciar: "No se pudo reiniciar y no se borró nada. Intenta de nuevo.",
  abrir: "No se pudo abrir esa cuenta. Intenta de nuevo.",
};
const VOLVER = { "/desarrollador": "Volver a la vista del desarrollador", "/docente": "Volver a mi sala", "/": "Volver a EDÜKA" };
const ERROR = "No se pudieron leer estos datos. Recarga la página.";
const PRINCIPAL = "min-h-11 w-full rounded-full bg-[#0061ff] px-5 text-sm font-semibold text-white transition hover:bg-[#0050d4] disabled:opacity-60";
const ENLACE = "inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline";

export default async function Pruebas({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const acceso = await accesoPruebas();
  // En una cuenta simulada la marca se queda: es de quien prueba, no del alumno.
  if (acceso === null && modoPrueba((await cookies()).getAll()) === "boton") return <QuitarBoton />;
  if (!acceso) redirect("/");
  const [{ perfil }, alumnos, { aviso, alumno }] = await Promise.all([
    obtenerPerfil(), leerSimulados(), searchParams,
  ]);
  const texto = typeof aviso === "string" ? AVISOS[aviso] : undefined;
  const lugar = lugarDe(acceso, perfil?.rol);
  const elegido = alumnos?.find(({ numero }) => String(numero) === alumno);

  return (
    <div className="min-h-dvh bg-[#f5f8ff] text-[#00286b]" style={{ fontFamily: "var(--font-body)" }}>
      <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-[#d4e1f7] bg-white px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <AvatarEduka className="h-12 w-12" />
          <div>
            <NombreEduka tono="navy" className="h-4" />
            <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>Pruebas</h1>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Link href={lugar} className="inline-flex min-h-11 items-center rounded-full bg-[#0061ff] px-4 text-sm font-semibold text-white transition hover:bg-[#0050d4]">{VOLVER[lugar]}</Link>
          <FormSalir>
            <button type="submit" className="min-h-11 rounded-full border border-[#d4e1f7] px-4 text-sm font-semibold transition hover:border-[#0061ff] hover:text-[#0061ff]">Salir</button>
          </FormSalir>
        </div>
      </header>
      <main className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-8">
        {texto && <p role={aviso === "listo" ? "status" : "alert"} className={`rounded-2xl px-4 py-3 text-sm font-semibold ${aviso === "listo" ? "bg-[#e3f6ea] text-[#14532d]" : "bg-[#fff4f2] text-[#7a1a10]"}`}>{texto}</p>}
        <ProveedorFecha>
          {elegido ? <Detalle alumno={elegido} /> : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <p className="max-w-[40rem] text-[15px] leading-7">
                  Entra como un alumno simulado, usa EDÜKA y mira en la sala de la profesora lo que hizo. No son alumnos reales.
                </p>
                {Boolean(alumnos?.length) && (
                  <div className="flex flex-wrap items-center gap-3">
                    <SelectorFecha />
                    <FormCuenta cuenta={SALA} className="min-h-11 rounded-full border border-[#0061ff] bg-white px-5 text-sm font-semibold text-[#0061ff] transition hover:bg-[#eef3fc] disabled:opacity-60">
                      Ver la sala de la profesora
                    </FormCuenta>
                  </div>
                )}
              </div>
              {!alumnos ? <Vacio texto={ERROR} error /> : alumnos.length === 0
                ? <Vacio texto="Todavía no se eligieron los alumnos simulados. Avisa a un desarrollador." />
                : (
                  <ul className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {alumnos.map((uno) => (
                      <li key={uno.numero} className="rounded-3xl border border-[#d4e1f7] bg-white p-5">
                        <h2 className="text-lg font-bold">{uno.nombre}</h2>
                        <Actividad alumno={uno} />
                        <div className="mt-4 space-y-2">
                          <FormCuenta cuenta={String(uno.numero)} className={PRINCIPAL}>Entrar como este alumno</FormCuenta>
                          <Link href={`/pruebas?alumno=${uno.numero}`} className="flex min-h-11 items-center justify-center rounded-full border border-[#d4e1f7] text-sm font-semibold transition hover:border-[#0061ff] hover:text-[#0061ff]">
                            Leer su conversación
                          </Link>
                          <Reiniciar cuenta={String(uno.numero)} nombre={uno.nombre} />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              {acceso === "desarrollador" && Boolean(alumnos?.length) && <div className="sm:max-w-sm"><Reiniciar cuenta="todos" /></div>}
            </>
          )}
        </ProveedorFecha>
      </main>
    </div>
  );
}

function Vacio({ texto, error = false }: { texto: string; error?: boolean }) {
  return <p role={error ? "alert" : undefined} className="rounded-3xl border border-[#d4e1f7] bg-white px-5 py-8 text-center text-sm text-[#44608f]">{texto}</p>;
}

function Actividad({ alumno }: { alumno: Simulado }) {
  if (!alumno.ultima) return <p className="mt-1 text-sm leading-6 text-[#44608f]">Todavía no hizo nada.</p>;
  return (
    <div className="mt-1 text-sm leading-6 text-[#44608f]">
      <p>Última actividad: {fecha.format(new Date(alumno.ultima))}</p>
      <p>
        {cuantos(alumno.conversaciones, "conversación", "conversaciones")} · {cuantos(alumno.practicas, "práctica", "prácticas")} · {cuantos(alumno.quizzes, "quiz", "quizzes")}
      </p>
      <p>Prueba de entrada: {alumno.prueba}</p>
    </div>
  );
}

async function Detalle({ alumno }: { alumno: Simulado }) {
  const turnos = await leerHiloSimulado(alumno.numero);
  return (
    <>
      <Link href="/pruebas" className={ENLACE}>← Volver a los alumnos</Link>
      <section className="flex flex-wrap items-end justify-between gap-4 rounded-3xl border border-[#d4e1f7] bg-white p-5">
        <div>
          <h2 className="text-lg font-bold">{alumno.nombre}</h2>
          <Actividad alumno={alumno} />
        </div>
        <div className="w-full space-y-2 sm:w-72">
          <FormCuenta cuenta={String(alumno.numero)} className={PRINCIPAL}>Entrar como este alumno</FormCuenta>
          <Reiniciar cuenta={String(alumno.numero)} nombre={alumno.nombre} />
        </div>
      </section>
      {!turnos ? <Vacio texto={ERROR} error /> : turnos.length === 0 ? <Vacio texto="Todavía no conversó con EDÜKA." /> : porConversacion(turnos).map((mensajes) => (
        <section key={mensajes[0].sesion_id} className="space-y-3">
          <h3 className="text-sm font-semibold text-[#44608f]">Conversación del {fecha.format(new Date(mensajes[0].creado))}</h3>
          {mensajes.map(({ turno_id, rol, texto }) => (
            <div key={turno_id} className={`max-w-[44rem] rounded-3xl px-4 py-4 sm:px-5 ${rol === "user" ? "border border-[#d4e1f7] bg-white" : "bg-[#0e1f45] text-white"}`}>
              <p className={`text-xs font-semibold ${rol === "user" ? "text-[#0061ff]" : "text-[#67e7ff]"}`}>{rol === "user" ? alumno.nombre : "EDÜKA"}</p>
              <div className="prose-chat mt-2 overflow-x-auto text-[15px] leading-7">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{texto ? (rol === "user" ? texto : paginasImpresasEnTexto(texto)) : "Sin texto"}</ReactMarkdown>
              </div>
            </div>
          ))}
        </section>
      ))}
    </>
  );
}
