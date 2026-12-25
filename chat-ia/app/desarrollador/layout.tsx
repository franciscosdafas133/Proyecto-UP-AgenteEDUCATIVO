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
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#d4e1f7] bg-white px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <AvatarEduka className="h-12 w-12" />
          <div>
            <NombreEduka tono="navy" className="h-4" />
            <h1 className="text-xl font-bold uppercase tracking-wide" style={{ fontFamily: "var(--font-display)" }}>Centro de control</h1>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <form action={ocultarNombres}>
            <input type="hidden" name="ocultar" value={ocultos ? "" : "1"} />
            <button type="submit" className={boton}>{ocultos ? "Mostrar nombres" : "Ocultar nombres"}</button>
          </form>
          <FormSalir><button type="submit" className={boton}>Salir</button></FormSalir>
        </div>
        <Menu />
        <Actualizar />
      </header>
      {children}
    </div>
  );
}
