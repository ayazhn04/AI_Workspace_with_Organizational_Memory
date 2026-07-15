import { useWorkspace } from "../store/workspace";

function badge(type: string) {
  if (type === "RISK_ALERT") return "bg-rose-50 text-rose-700 border-rose-200";
  if (type === "ADD_TASK") return "bg-indigo-50 text-indigo-700 border-indigo-200";
  if (type === "SET_DEADLINE") return "bg-amber-50 text-amber-700 border-amber-200";
  return "bg-zinc-50 text-zinc-700 border-zinc-200";
}

export default function SuggestionsPanel() {
  const suggestions = useWorkspace((s) => s.suggestions);
  const lastWsMessageType = useWorkspace((s) => s.lastWsMessageType);
  const applySuggestion = useWorkspace((s) => s.applySuggestion);
  const dismissSuggestion = useWorkspace((s) => s.dismissSuggestion);

  const pending = suggestions.filter((s) => s.status === "pending").slice(0, 6);

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm font-semibold">AI Suggestions</div>
          <div className="text-xs text-zinc-500">Suggest → confirm → apply</div>
          <div className="text-[11px] text-zinc-400">Last WS message type: {lastWsMessageType ?? "none"}</div>
        </div>
        <div className="rounded-full bg-zinc-100 px-2 py-1 text-xs text-zinc-700">
          {pending.length} pending
        </div>
      </div>

      <div className="mt-3 space-y-2">
        {pending.length === 0 && (
          <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3 text-sm text-zinc-600">
            No pending suggestions right now.
          </div>
        )}

        {pending.map((s) => (
          <div key={s.id} className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-sm font-semibold">{s.title}</div>
                <div className="mt-1 text-xs text-zinc-600">{s.detail}</div>
              </div>
              <span className={`rounded-full border px-2 py-1 text-xs ${badge(s.type)}`}>{s.type}</span>
            </div>

            <div className="mt-3 flex gap-2">
              <button
                onClick={() => applySuggestion(s.id)}
                className="rounded-xl bg-zinc-900 px-3 py-2 text-xs font-medium text-white hover:bg-zinc-800"
              >
                Apply
              </button>
              <button
                onClick={() => dismissSuggestion(s.id)}
                className="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs hover:bg-zinc-50"
              >
                Dismiss
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
