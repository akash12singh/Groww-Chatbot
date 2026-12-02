"use client";

import { useEffect, useRef, useState } from "react";
import { ask } from "@/lib/apiClient";
import type { Message } from "@/lib/types";
import { MessageList } from "./MessageList";
import { Composer } from "./Composer";
import { ExampleChips } from "./ExampleChips";

const EXAMPLES = [
  "What is the expense ratio of HDFC Flexi Cap Fund Direct Growth?",
  "What is the lock-in period for HDFC ELSS Tax Saver Fund?",
  "How do I download my capital-gains statement?",
];

export function ChatShell() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (messages.length === 0 && !busy) return;
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  async function submit(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setMessages((m) => [...m, { role: "user", text: q }]);
    setBusy(true);
    try {
      const data = await ask(q);
      setMessages((m) => [...m, { role: "assistant", data }]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          error: e instanceof Error ? e.message : "Something went wrong.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  const empty = messages.length === 0;

  return (
    <div className="mx-auto flex h-dvh w-full max-w-3xl flex-col overflow-x-hidden bg-white shadow-sm">
      <header className="flex shrink-0 items-center justify-between gap-3 border-b px-4 py-3">
        <h1 className="min-w-0 truncate text-sm font-semibold text-gray-900">
          HDFC MF FAQ — facts only
        </h1>
        <span className="shrink-0 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
          Facts-only · No investment advice
        </span>
      </header>

      <main className="flex-1 overflow-y-auto px-4 py-6">
        {empty ? (
          <div className="mt-10 text-center sm:mt-16">
            <h2 className="text-balance text-xl font-semibold text-gray-900">
              Ask me factual questions about HDFC Mutual Fund schemes.
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm text-gray-500">
              Expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer,
              benchmark, statement downloads.
            </p>
            <ExampleChips examples={EXAMPLES} onPick={submit} />
            <p className="mt-8 text-xs text-gray-400">
              Facts-only. No investment advice.
            </p>
          </div>
        ) : (
          <MessageList messages={messages} busy={busy} />
        )}
        <div ref={endRef} />
      </main>

      <Composer onSend={submit} disabled={busy} />
    </div>
  );
}
