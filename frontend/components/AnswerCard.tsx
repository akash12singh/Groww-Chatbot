import type { AskResponse } from "@/lib/types";

export function AnswerCard({ data }: { data: AskResponse }) {
  return (
    <div className="max-w-[90%] break-words rounded-2xl border bg-white px-4 py-3 text-sm shadow-sm">
      <p className="leading-relaxed text-gray-800">{data.answer}</p>
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
        <a
          href={data.citation.url}
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium text-emerald-700 underline underline-offset-2 hover:text-emerald-800"
        >
          Source: {data.citation.label}
        </a>
        <span className="text-gray-400">
          Last updated from sources: {data.last_updated}
        </span>
      </div>
      {data.refused && (
        <span className="mt-2 inline-block rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
          facts-only
        </span>
      )}
    </div>
  );
}
