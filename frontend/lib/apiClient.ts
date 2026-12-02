import type { AskResponse } from "./types";

export async function ask(question: string): Promise<AskResponse> {
  const res = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error("I couldn't answer that right now. Please try again.");
  return (await res.json()) as AskResponse;
}
