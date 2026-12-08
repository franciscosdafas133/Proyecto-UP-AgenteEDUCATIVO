"use client";

export function EnlaceDetalle({ id, className, children }: { id: string; className?: string; children: React.ReactNode }) {
  return (
    <a
      href={`#${id}`}
      className={className}
      onClick={() => {
        const nodo = document.getElementById(id);
        if (nodo instanceof HTMLDetailsElement) nodo.open = true;
      }}
    >
      {children}
    </a>
  );
}
