// Tarjeta de una sección de la sala del docente. Antes era un desplegable; con las
// pestañas cada sección ya está a la vista. El id sirve de ancla desde el resumen.
export function Desplegable({ id, titulo, ayuda, children }: {
  id: string;
  titulo: string;
  ayuda?: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-24 rounded-3xl border border-[#d4e1f7] bg-white p-6">
      <h2 className="text-lg font-bold">{titulo}</h2>
      {ayuda ? <p className="mt-1.5 text-sm leading-6 text-[#44608f]">{ayuda}</p> : null}
      <div className="mt-5">{children}</div>
    </section>
  );
}
