"use client";

// Cambia de sección al elegirla, sin botón «Filtrar». Conserva la vista y el periodo.
export function SelectorSeccion({ ruta, todas, secciones, seleccion, invalida, ocultos }: {
  ruta: string;
  /** Lo que dice la opción sin sección. */
  todas: string;
  secciones: { id: string; nombre: string }[];
  seleccion: string;
  invalida: boolean;
  ocultos: Record<string, string | undefined>;
}) {
  return (
    <form action={ruta} className="flex items-center gap-2 text-sm">
      {Object.entries(ocultos).map(([clave, valor]) => valor && <input key={clave} type="hidden" name={clave} value={valor} />)}
      <label htmlFor="seccion" className="text-[#44608f]">Sección</label>
      <span className="relative">
        <select
          key={invalida ? "invalida" : seleccion || "todas"}
          id="seccion"
          name="seccion"
          defaultValue={invalida ? "invalida" : seleccion}
          onChange={(evento) => evento.currentTarget.form?.requestSubmit()}
          className="h-11 w-full appearance-none rounded-xl border border-[#d4e1f7] bg-white pl-3 pr-9 font-semibold"
        >
          {invalida && <option value="invalida" disabled>Sección no disponible</option>}
          <option value="">{todas}</option>
          {secciones.map(({ id, nombre }) => <option key={id} value={id}>{nombre}</option>)}
        </select>
        <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#44608f]">
          <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <noscript>
        <button className="rounded-lg bg-[#eef3fc] px-3 py-1.5 font-semibold" type="submit">Filtrar</button>
      </noscript>
    </form>
  );
}
