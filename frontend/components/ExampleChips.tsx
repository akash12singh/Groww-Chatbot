export function ExampleChips({
  examples,
  onPick,
}: {
  examples: string[];
  onPick: (q: string) => void;
}) {
  return (
    <div className="mx-auto mt-8 flex w-full max-w-md flex-col items-center gap-2">
      {examples.map((q) => (
        <button
          key={q}
          type="button"
          onClick={() => onPick(q)}
          className="w-full rounded-xl border bg-white px-4 py-2.5 text-left text-sm text-gray-700 transition hover:border-emerald-300 hover:bg-emerald-50/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
        >
          {q}
        </button>
      ))}
    </div>
  );
}
