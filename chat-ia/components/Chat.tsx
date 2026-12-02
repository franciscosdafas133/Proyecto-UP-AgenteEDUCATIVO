"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { uid, type Conversation, type Message } from "@/lib/types";
import Sidebar from "./Sidebar";
import Composer from "./Composer";
import MessageBubble from "./MessageBubble";
import { MenuIcon, SparkIcon } from "./icons";

const STORAGE_KEY = "chat-ia:conversations";

const SUGGESTIONS = [
  "¿Qué es una oración simple?",
  "¿Cuándo llevan tilde las palabras agudas?",
  "Revisa esta oración: Los libros de Vargas Llosa, son muy buenos.",
  "Hazme un quiz de 5 preguntas sobre las palabras agudas.",
];

export default function Chat({ docente = false, usuarioId }: { docente?: boolean; usuarioId: string }) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [streamingId, setStreamingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [loaded, setLoaded] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  const storageKey = `${STORAGE_KEY}:${usuarioId}`;

  const active = conversations.find((c) => c.id === activeId) ?? null;
  const messages = active?.messages ?? [];

  /* Cada cuenta ve solo sus conversaciones. El historial viejo del navegador no se mezcla. */
  useEffect(() => {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) {
        const list: Conversation[] = JSON.parse(saved);
        setConversations(list);
        if (list.length) setActiveId([...list].sort((a, b) => b.updatedAt - a.updatedAt)[0].id);
      } else {
        setConversations([]);
        setActiveId(null);
      }
    } catch {}
    setDark(document.documentElement.classList.contains("dark"));
    setLoaded(true);
  }, [storageKey]);

  useEffect(() => {
    if (!loaded) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify(conversations));
    } catch {}
  }, [conversations, loaded, storageKey]);

  /* ---------- Autoscroll (solo si el usuario está abajo) ---------- */
  useEffect(() => {
    if (stickToBottom.current) bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  /* ---------- Helpers de estado ---------- */
  const updateConv = useCallback((id: string, fn: (c: Conversation) => Conversation) => {
    setConversations((prev) => prev.map((c) => (c.id === id ? fn(c) : c)));
  }, []);

  const appendToMessage = (convId: string, msgId: string, chunk: string) =>
    updateConv(convId, (c) => ({
      ...c,
      updatedAt: Date.now(),
      messages: c.messages.map((m) => (m.id === msgId ? { ...m, content: m.content + chunk } : m)),
    }));

  /* ---------- Llamada al backend con streaming ---------- */
  const streamReply = async (convId: string, history: Message[], sesionId?: string) => {
    const assistant: Message = { id: uid(), role: "assistant", content: "", createdAt: Date.now() };
    updateConv(convId, (c) => ({ ...c, messages: [...history, assistant], updatedAt: Date.now() }));
    setStreamingId(assistant.id);
    setError(null);
    stickToBottom.current = true;

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          messages: history.map(({ role, content }) => ({ role, content })),
          sesionId,
        }),
      });
      if (!res.ok || !res.body) throw new Error((await res.text()) || `Error ${res.status}`);
      const nuevaSesion = res.headers.get("x-sesion-id");
      if (nuevaSesion) updateConv(convId, (c) => ({ ...c, sesionId: nuevaSesion }));

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        appendToMessage(convId, assistant.id, decoder.decode(value, { stream: true }));
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setError((e as Error).message || "No se pudo obtener respuesta");
        // Quita la burbuja vacía si falló antes de recibir texto
        updateConv(convId, (c) => ({
          ...c,
          messages: c.messages.filter((m) => !(m.id === assistant.id && m.content === "")),
        }));
      }
    } finally {
      setStreamingId(null);
      abortRef.current = null;
    }
  };

  const send = (text: string) => {
    const userMsg: Message = { id: uid(), role: "user", content: text, createdAt: Date.now() };
    let convId = activeId;
    let history: Message[];

    if (!active) {
      const conv: Conversation = {
        id: uid(),
        title: text.slice(0, 40) + (text.length > 40 ? "…" : ""),
        messages: [],
        updatedAt: Date.now(),
      };
      setConversations((prev) => [conv, ...prev]);
      setActiveId(conv.id);
      convId = conv.id;
      history = [userMsg];
    } else {
      history = [...active.messages, userMsg];
    }
    streamReply(convId!, history, active?.sesionId);
  };

  const regenerate = () => {
    if (!active) return;
    const msgs = [...active.messages];
    while (msgs.length && msgs[msgs.length - 1].role === "assistant") msgs.pop();
    if (msgs.length) streamReply(active.id, msgs, active.sesionId);
  };

  const stop = () => abortRef.current?.abort();

  const newChat = () => {
    stop();
    setActiveId(null);
    setError(null);
    setSidebarOpen(false);
  };

  const deleteChat = (id: string) => {
    if (id === activeId) newChat();
    setConversations((prev) => prev.filter((c) => c.id !== id));
  };

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {}
  };

  const isStreaming = streamingId !== null;

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        open={sidebarOpen}
        dark={dark}
        onSelect={(id) => {
          if (isStreaming) stop();
          setActiveId(id);
          setError(null);
          setSidebarOpen(false);
        }}
        onNew={newChat}
        onDelete={deleteChat}
        onToggleTheme={toggleTheme}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-zinc-200 px-4 dark:border-zinc-800">
          <button onClick={() => setSidebarOpen(true)} className="rounded-md p-1.5 md:hidden" title="Menú">
            <MenuIcon className="h-5 w-5" />
          </button>
          <h1 className="truncate font-semibold">{active?.title ?? "Pluma Académica"}</h1>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {docente && <a href="/docente" className="text-indigo-600">Docente</a>}
            <form action="/auth/salir" method="post">
              <button className="text-zinc-500">Salir</button>
            </form>
          </div>
        </header>

        <div ref={scrollRef} onScroll={onScroll} className="scroll-thin flex-1 overflow-y-auto">
          {messages.length === 0 ? (
            <EmptyState onPick={send} />
          ) : (
            <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
              {messages.map((m, i) => (
                <MessageBubble
                  key={m.id}
                  message={m}
                  streaming={m.id === streamingId}
                  isLast={i === messages.length - 1}
                  onRegenerate={!isStreaming ? regenerate : undefined}
                />
              ))}
              {error && (
                <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
                  {error}{" "}
                  <button onClick={regenerate} className="font-medium underline">Reintentar</button>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        <Composer onSend={send} onStop={stop} isStreaming={isStreaming} />
      </main>
    </div>
  );
}

function EmptyState({ onPick }: { onPick: (t: string) => void }) {
  return (
    <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center px-4 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white">
        <SparkIcon className="h-6 w-6" />
      </div>
      <h2 className="text-2xl font-semibold">Pluma Académica</h2>
      <p className="mt-2 text-sm text-zinc-500">Pregunta sobre Nivelación en Lenguaje. La respuesta sale del material del curso.</p>
      <div className="mt-8 grid w-full gap-2 sm:grid-cols-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} onClick={() => onPick(s)}
            className="rounded-xl border border-zinc-200 px-4 py-3 text-left text-sm text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900">
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
