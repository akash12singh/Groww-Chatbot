"use client";

import { useState } from "react";

export function Composer({
  onSend,
  disabled,
}: {
  onSend: (text: string) => void;
  disabled: boolean;
}) {
  const [value, setValue] = useState("");

  function send() {
    if (!value.trim() || disabled) return;
    onSend(value);
    setValue("");
  }

  return (
    <div className="sticky bottom-0 shrink-0 border-t bg-white/90 px-4 py-3 backdrop-blur">
      <div className="flex items-end gap-2 rounded-2xl border bg-white px-3 py-2 shadow-sm focus-within:border-emerald-400">
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
          rows={1}
          maxLength={500}
          aria-label="Ask a factual question about HDFC Mutual Fund schemes"
          placeholder="Ask about expense ratio, exit load, lock-in…"
          className="max-h-32 flex-1 resize-none bg-transparent text-sm text-gray-900 outline-none placeholder:text-gray-400"
        />
        <button
          type="button"
          onClick={send}
          disabled={disabled || !value.trim()}
          className="rounded-xl bg-gray-900 px-4 py-2 text-sm font-medium text-white transition disabled:opacity-40"
        >
          Send
        </button>
      </div>
      <p className="mt-2 text-center text-[11px] text-gray-400">
        Facts-only. No investment advice.
      </p>
    </div>
  );
}
