export type Citation = { label: string; url: string };

export type AskResponse = {
  answer: string;
  citation: Citation;
  last_updated: string;
  refused: boolean;
  refusal_reason: string | null;
  meta: { intent: string; top_k: number; latency_ms: number };
};

export type Message =
  | { role: "user"; text: string }
  | { role: "assistant"; data: AskResponse }
  | { role: "assistant"; error: string };
