"use client";

import { useEffect, useRef } from "react";
import type { Conversation } from "@/lib/types";
import { ChatIcon, MoonIcon, PlusIcon, SunIcon, TrashIcon } from "./icons";

interface Props {
  conversations: Conversation[];
  activeId: string | null;
  open: boolean;
  dark: boolean;
  onSelect: (id: string) => void;
  onNew: () => void;
  onDelete: (id: string) => void;
  onToggleTheme: () => void;
  onClose: () => void;
}

export default function Sidebar(p: Props) {
  const panel = useRef<HTMLElement>(null);
  const cerrarMenu = useRef(p.onClose);
  cerrarMenu.current = p.onClose;
  const sorted = [...p.conversations].sort((a, b) => b.updatedAt - a.updatedAt);

  useEffect(() => {
    if (!p.open) return;
    const antes = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panel.current?.querySelector("button")?.focus();
    const cerrar = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") {
        cerrarMenu.current();
        return;
      }
      if (evento.key !== "Tab" || !panel.current) return;
      const foco = [...panel.current.querySelectorAll<HTMLElement>("button, a[href], input, select, textarea")]
        .filter((nodo) => !nodo.hasAttribute("disabled"));
      if (!foco.length) return;
      const primero = foco[0];
      const ultimo = foco[foco.length - 1];
      if (evento.shiftKey && document.activeElement === primero) {
        evento.preventDefault();
        ultimo.focus();
      } else if (!evento.shiftKey && document.activeElement === ultimo) {
        evento.preventDefault();
        primero.focus();
      }
    };
    document.addEventListener("keydown", cerrar);
    return () => {
      document.removeEventListener("keydown", cerrar);
      antes?.focus();
    };
  }, [p.open]);

  return (
    <>
      {/* Fondo oscuro en móvil */}
      {p.open && (
        <div onClick={p.onClose} className="fixed inset-0 z-20 bg-black/40 md:hidden" />
      )}
      <aside
        ref={panel}
        role={p.open ? "dialog" : undefined}
        aria-modal={p.open ? true : undefined}
        aria-label={p.open ? "Menú de conversaciones" : undefined}
        className={`fixed inset-y-0 left-0 z-30 flex w-72 flex-col border-r border-zinc-200 bg-zinc-50 transition-transform dark:border-zinc-800 dark:bg-zinc-900 md:static md:flex md:translate-x-0 ${
          p.open ? "translate-x-0" : "-translate-x-full max-md:hidden"
        }`}
      >
        <div className="p-3">
          <button onClick={p.onNew}
            className="flex w-full items-center gap-2 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-800 dark:hover:bg-zinc-700">
            <PlusIcon /> Nueva conversación
          </button>
        </div>

        <nav className="scroll-thin flex-1 space-y-0.5 overflow-y-auto px-2">
          {sorted.length === 0 && (
            <p className="px-3 py-6 text-center text-sm text-zinc-400">Sin conversaciones</p>
          )}
          {sorted.map((c) => (
            <div key={c.id}
              className={`group flex items-center rounded-lg text-sm ${
                c.id === p.activeId
                  ? "bg-zinc-200 dark:bg-zinc-800"
                  : "hover:bg-zinc-100 dark:hover:bg-zinc-800/60"
              }`}>
              <button onClick={() => p.onSelect(c.id)}
                className="flex min-w-0 flex-1 items-center gap-2 px-3 py-2 text-left">
                <ChatIcon className="h-4 w-4 shrink-0 text-zinc-400" />
                <span className="truncate">{c.title}</span>
              </button>
              <button onClick={() => p.onDelete(c.id)} title="Eliminar" aria-label="Eliminar conversación"
                className="mr-1 rounded p-1.5 text-zinc-400 opacity-0 hover:text-red-500 focus-visible:opacity-100 group-hover:opacity-100">
                <TrashIcon className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </nav>

        <div className="border-t border-zinc-200 p-3 dark:border-zinc-800">
          <button onClick={p.onToggleTheme}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-zinc-100 dark:hover:bg-zinc-800">
            {p.dark ? <SunIcon /> : <MoonIcon />}
            {p.dark ? "Modo claro" : "Modo oscuro"}
          </button>
        </div>
      </aside>
    </>
  );
}
