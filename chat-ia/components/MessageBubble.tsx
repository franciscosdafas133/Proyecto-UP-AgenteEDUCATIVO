"use client";

import { memo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message } from "@/lib/types";
import { CheckIcon, CopyIcon, RefreshIcon, SparkIcon } from "./icons";

interface Props {
  message: Message;
  streaming?: boolean;
  isLast?: boolean;
  onRegenerate?: () => void;
}

function MessageBubble({ message, streaming, isLast, onRegenerate }: Props) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
    } catch {
      /* el navegador puede negar el portapapeles */
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-3xl bg-zinc-100 px-4 py-2.5 dark:bg-zinc-800">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="group flex gap-3">
      <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white">
        <SparkIcon className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        {message.content === "" && streaming ? (
          <TypingDots />
        ) : (
          <div className={`prose-chat ${streaming ? "cursor-blink" : ""}`}>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          </div>
        )}

        {!streaming && message.content && (
          <div className="mt-2 flex gap-1 text-zinc-500 opacity-0 transition group-hover:opacity-100 focus-within:opacity-100">
            <button onClick={copy} title="Copiar" aria-label="Copiar respuesta"
              className="rounded-md p-1.5 hover:bg-zinc-100 focus-visible:opacity-100 dark:hover:bg-zinc-800">
              {copied ? <CheckIcon /> : <CopyIcon />}
            </button>
            {isLast && onRegenerate && (
              <button onClick={onRegenerate} title="Regenerar respuesta" aria-label="Regenerar respuesta"
                className="rounded-md p-1.5 hover:bg-zinc-100 focus-visible:opacity-100 dark:hover:bg-zinc-800">
                <RefreshIcon />
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function TypingDots() {
  return (
    <div className="flex h-7 items-center gap-1" aria-hidden="true">
      {[0, 150, 300].map((d) => (
        <span key={d} className="h-2 w-2 animate-bounce rounded-full bg-zinc-400"
          style={{ animationDelay: `${d}ms` }} />
      ))}
    </div>
  );
}

export default memo(MessageBubble);
