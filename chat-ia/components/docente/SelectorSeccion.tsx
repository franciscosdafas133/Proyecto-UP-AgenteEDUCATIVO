"use client";

// Cambia de sección al elegirla, sin botón «Filtrar». Conserva la vista y el periodo.
export function SelectorSeccion({ secciones, seleccion, invalida, ocultos }: {
  secciones: { id: string; nombre: string }[];
  seleccion: string;
  invalida: boolean;
  ocultos: Record<string, string | undefined>;
}) {
  return (
    <form action="/docente" className="flex items-center gap-2 text-sm">
      {Object.entries(ocultos).map(([clave, valor]) => valor && <input key={clave} type="hidden" name={clave} value={valor} />)}
      <label htmlFor="seccion" className="text-[#44608f]">Sección</label>
      <select
        key={invalida ? "invalida" : seleccion || "todas"}
        id="seccion"
        name="seccion"
        defaultValue={invalida ? "invalida" : seleccion}
        onChange={(evento) => evento.currentTarget.form?.requestSubmit()}
        className="rounded-xl border border-[#d4e1f7] bg-white px-3 py-1.5 font-semibold"
      >
        {invalida && <option value="invalida" disabled>Sección no disponible</option>}
        <option value="">Todas mis secciones</option>
        {secciones.map(({ id, nombre }) => <option key={id} value={id}>{nombre}</option>)}
      </select>
      <noscript>
        <button className="rounded-lg bg-[#eef3fc] px-3 py-1.5 font-semibold" type="submit">Filtrar</button>
      </noscript>
    </form>
  );
}
