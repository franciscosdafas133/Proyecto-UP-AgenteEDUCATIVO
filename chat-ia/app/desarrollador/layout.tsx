import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { ocultarNombres } from "@/app/desarrollador/acciones";
import { Actualizar } from "@/components/desarrollador/Actualizar";
import { Menu } from "@/components/desarrollador/Menu";
import FormSalir from "@/components/FormSalir";
import { AvatarEduka, NombreEduka } from "@/components/Marca";
import { esEquipo, nombresOcultos } from "@/lib/desarrollador-datos";

const boton = "min-h-11 rounded-full border border-[#d4e1f7] px-4 text-sm font-semibold transition hover:border-[#0061ff] hover:text-[#0061ff]";

// La cabecera de todo /desarrollador. No protege por sí sola: cada página y cada acción vuelve a comprobar el permiso.
export default async function CentroDeControl({ children }: { children: ReactNode }) {
  if (!(await esEquipo())) redirect("/");
  const ocultos = await nombresOcultos();
  return (
    // Actualizar compensa lo que se mueve; si el navegador también lo hiciera, se movería dos veces.
    <div className="min-h-dvh bg-[#f5f8ff] text-[#00286b] [overflow-anchor:none]" style={{ fontFamily: "var(--font-body)" }}>
      <header className="relative flex flex-wrap items-center justify-between gap-2 border-b border-[#d4e1f7] bg-white px-4 py-2 sm:gap-3 sm:px-6 sm:py-3">
        <div className="flex items-center gap-2 max-sm:flex-1 sm:gap-3">
          <AvatarEduka className="h-10 w-10 sm:h-12 sm:w-12" />
          <div>
            <NombreEduka tono="navy" className="h-4" />
            <h1 className="font-bold uppercase leading-5 sm:text-xl sm:leading-7 sm:tracking-wide" style={{ fontFamily: "var(--font-display)" }}>Centro de control</h1>
            <Actualizar />
          </div>
        </div>
        {/* En el celular «Salir» baja a la fila del menú. */}
        <div className="contents items-center gap-2 sm:flex">
          <form action={ocultarNombres}>
            <input type="hidden" name="ocultar" value={ocultos ? "" : "1"} />
            <button type="submit" className={boton}>{ocultos ? "Mostrar nombres" : "Ocultar nombres"}</button>
          </form>
          <div className="self-start max-sm:order-1"><FormSalir><button type="submit" className={boton}>Salir</button></FormSalir></div>
        </div>
        <Menu />
      </header>
      {children}
    </div>
  );
}
