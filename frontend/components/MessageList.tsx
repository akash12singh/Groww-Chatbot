import type { Message } from "@/lib/types";
import { AnswerCard } from "./AnswerCard";

export function MessageList({
  messages,
  busy,
}: {
  messages: Message[];
  busy: boolean;
}) {
  return (
    <div className="flex flex-col gap-4" role="log" aria-live="polite">
      {messages.map((m, i) =>
        m.role === "user" ? (
          <div
            key={i}
            className="ml-auto max-w-[85%] break-words rounded-2xl bg-gray-900 px-4 py-2 text-sm text-white"
          >
            {m.text}
          </div>
        ) : "data" in m ? (
          <AnswerCard key={i} data={m.data} />
        ) : (
          <div
            key={i}
            className="max-w-[85%] break-words rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {m.error}
          </div>
        )
      )}
      {busy && (
        <div className="flex items-center gap-2 text-sm text-gray-400">
          <span className="inline-flex gap-1" aria-hidden>
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-300 [animation-delay:-0.2s]" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-300 [animation-delay:-0.1s]" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-300" />
          </span>
          Thinking…
        </div>
      )}
    </div>
  );
}
