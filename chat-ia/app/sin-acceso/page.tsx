import { redirect } from "next/navigation";
import MarcoIngreso from "@/app/login/layout";
import FormSalir from "@/components/FormSalir";
import { comprobarAcceso } from "@/lib/acceso";
import { createClient } from "@/lib/supabase/server";

const FOCO = "outline-none focus-visible:ring-2 focus-visible:ring-[#0061ff] focus-visible:ring-offset-2 dark:focus-visible:ring-[#67e7ff] dark:focus-visible:ring-offset-[#111c35]";

export default async function SinAcceso() {
  const supabase = await createClient();
  const [{ data: { user } }, acceso] = await Promise.all([supabase.auth.getUser(), comprobarAcceso(supabase)]);
  if (!user) redirect("/login");
  if (acceso === "pasa") redirect("/");
  return (
    <MarcoIngreso>
      <section
        aria-labelledby="titulo-acceso"
        className="relative my-6 rounded-3xl border border-[#d4e1f7] bg-white p-5 text-center shadow-[0_18px_40px_-24px_rgba(0,40,107,0.45)] dark:border-white/10 dark:bg-[#111c35]"
      >
        <h2 id="titulo-acceso" className="text-balance text-2xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>
          {acceso === "fuera" ? "No estás en la lista" : "No pudimos comprobar tu cuenta"}
        </h2>
        {acceso === "fuera" ? (
          <>
            <p className="mt-3 font-semibold leading-6 [overflow-wrap:anywhere]">{user.email}</p>
            <p className="text-balance leading-6">no está en la lista de la clase. Avisa a tu docente.</p>
          </>
        ) : <p className="mt-3 leading-6">Inténtalo otra vez.</p>}
        {/* Un formulario y no un enlace: pide la portada de nuevo al servidor, sin lo que guarde el navegador. */}
        <form action="/" className="mt-5">
          <button type="submit" className={`min-h-11 w-full rounded-full bg-[#0061ff] px-3 py-2.5 font-medium text-white shadow-[0_8px_24px_-8px_rgba(0,97,255,0.6)] transition hover:bg-[#0050d4] motion-reduce:transition-none ${FOCO}`}>
            Volver a intentar
          </button>
        </form>
        <FormSalir>
          <button type="submit" className={`mt-2 min-h-11 min-w-11 rounded-sm px-3 text-sm font-semibold text-[#0050d4] underline dark:text-[#67e7ff] ${FOCO}`}>Salir</button>
        </FormSalir>
      </section>
    </MarcoIngreso>
  );
}
