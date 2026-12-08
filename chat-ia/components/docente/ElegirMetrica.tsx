"use client";

// Abre el desplegable elegido y lo trae a la vista. El resumen de arriba no se mueve.
export function ElegirMetrica({ opciones }: { opciones: { id: string; nombre: string }[] }) {
  return (
    <label className="flex flex-wrap items-center gap-3 text-sm">
      <span className="font-semibold">Ver una métrica</span>
      <select
        aria-label="Ver una métrica"
        className="rounded-lg border border-[#d4e1f7] bg-white px-3 py-2"
        defaultValue=""
        onChange={(evento) => {
          const id = evento.currentTarget.value;
          const nodo = document.getElementById(id);
          if (nodo instanceof HTMLDetailsElement) {
            nodo.open = true;
            nodo.scrollIntoView({ behavior: "smooth", block: "start" });
          }
          evento.currentTarget.value = "";
        }}
      >
        <option value="">Elegir…</option>
        {opciones.map((opcion) => (
          <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>
        ))}
      </select>
    </label>
  );
}
