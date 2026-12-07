"use client";

import { useEffect, useRef } from "react";
import type { Conversation } from "@/lib/types";
import { ChatIcon, PlusIcon } from "./icons";

interface Props {
  conversations: Conversation[];
  activeId: string | null;
  open: boolean;
  onSelect: (id: string) => void;
  onNew: () => void;
  onClose: () => void;
}

export default function Sidebar(p: Props) {
  const panel = useRef<HTMLElement>(null);
  const nuevaConversacion = useRef<HTMLButtonElement>(null);
  const cerrarMenu = useRef(p.onClose);
  cerrarMenu.current = p.onClose;
  const sorted = [...p.conversations].sort((a, b) => b.updatedAt - a.updatedAt);

  useEffect(() => {
    if (!p.open) return;
    const antes = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const panelActual = panel.current;
    const nuevaActual = nuevaConversacion.current;
    const escritorio = window.matchMedia("(min-width: 48rem)");
    const cambiarAncho = () => {
      if (escritorio.matches) cerrarMenu.current();
    };
    if (escritorio.matches) {
      cambiarAncho();
      return;
    }
    panelActual?.querySelector("button")?.focus();
    const cerrar = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") {
        cerrarMenu.current();
        return;
      }
      if (evento.key !== "Tab" || !panelActual) return;
      const foco = [...panelActual.querySelectorAll<HTMLElement>("button, a[href], input, select, textarea")]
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
    escritorio.addEventListener("change", cambiarAncho);
    return () => {
      document.removeEventListener("keydown", cerrar);
      escritorio.removeEventListener("change", cambiarAncho);
      if (escritorio.matches) {
        const enfocado = document.activeElement;
        if (!panelActual?.contains(enfocado) || !(enfocado instanceof Element) || !enfocado.getClientRects().length) {
          nuevaActual?.focus();
        }
      } else {
        antes?.focus();
      }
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
        className={`pluma-sidebar fixed inset-y-0 left-0 z-30 flex flex-col transition-transform md:static md:flex md:translate-x-0 ${
          p.open ? "translate-x-0" : "-translate-x-full max-md:hidden"
        }`}
      >
        <div className="pluma-sidebar-title">
          <div className="pluma-sidebar-label">
            <h2>Historial</h2>
            <button type="button" onClick={p.onClose} aria-label="Cerrar historial" className="pluma-history-toggle md:hidden">
              <span aria-hidden="true">×</span>
            </button>
          </div>
          <button ref={nuevaConversacion} onClick={p.onNew}
            className="pluma-new-chat">
            <PlusIcon /> Nueva conversación
          </button>
        </div>

        <nav aria-label="Historial de chat" className="scroll-thin flex-1 space-y-1 overflow-y-auto px-3">
          {sorted.length === 0 && (
            <p className="pluma-sidebar-empty">Sin conversaciones</p>
          )}
          {sorted.map((c) => (
            <button key={c.id} type="button" onClick={() => p.onSelect(c.id)}
              aria-current={c.id === p.activeId ? "true" : undefined}
              className="pluma-sidebar-entry">
              <ChatIcon className="h-4 w-4 shrink-0" />
              <span className="truncate">{c.title}</span>
            </button>
          ))}
        </nav>

      </aside>
    </>
  );
}
