export function Desplegable({ id, titulo, ayuda, children }: {
  id: string;
  titulo: string;
  ayuda?: string;
  children: React.ReactNode;
}) {
  return (
    <details id={id} className="group scroll-mt-6 rounded-3xl border border-[#d4e1f7] bg-white p-6">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 [&::-webkit-details-marker]:hidden">
        <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#0061ff]" style={{ fontFamily: "var(--font-display)" }}>
          {titulo}
        </h2>
        <span className="shrink-0 text-xs font-semibold text-[#0061ff] group-open:hidden">Abrir</span>
        <span className="hidden shrink-0 text-xs font-semibold text-[#0061ff] group-open:inline">Cerrar</span>
      </summary>
      {ayuda ? <p className="mt-3 text-sm leading-6 text-[#44608f]">{ayuda}</p> : null}
      <div className="mt-5">{children}</div>
    </details>
  );
}
