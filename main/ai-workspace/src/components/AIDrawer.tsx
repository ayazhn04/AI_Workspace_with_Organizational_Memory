import { X } from "lucide-react";
import { useState } from "react";
import { useWorkspace } from "../store/workspace";

export default function AIDrawer({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [q, setQ] = useState("");
  const searchAll = useWorkspace((s) => s.searchAll);

  const results = q.trim() ? searchAll(q) : null;

  return (
    <div className={`fixed inset-0 z-50 transition ${open ? "pointer-events-auto" : "pointer-events-none"}`}>
      <div
        onClick={onClose}
        className={`absolute inset-0 bg-black/30 transition ${open ? "opacity-100" : "opacity-0"}`}
      />
      <div className={`absolute right-0 top-0 h-full w-full max-w-md bg-white shadow-2xl transition-transform ${open ? "translate-x-0" : "translate-x-full"}`}>
        <div className="flex items-center justify-between border-b border-zinc-200 p-4">
          <div>
            <div className="text-sm font-semibold">AI Assistant</div>
            <div className="text-xs text-zinc-500">Search tasks, meetings, and chat</div>
          </div>
          <button onClick={onClose} className="rounded-xl p-2 hover:bg-zinc-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="flex h-[calc(100%-72px)] flex-col">
          <div className="flex-1 overflow-auto p-4">
            {!results && (
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3 text-sm">
                Try: “deadline”, “calendar”, “API contracts”, “Sprint Planning”
              </div>
            )}

            {results && (
              <div className="space-y-4">
                <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3 text-sm">
                  Results for <span className="font-semibold">{q}</span>
                </div>

                <section className="space-y-2">
                  <div className="text-xs font-semibold text-zinc-500">Meetings</div>
                  {results.meetings.slice(0, 5).map((m) => (
                    <div key={m.id} className="rounded-2xl border border-zinc-200 bg-white p-3 text-sm">
                      <div className="font-semibold">{m.title}</div>
                      <div className="mt-1 text-xs text-zinc-500 line-clamp-2">{m.summary}</div>
                    </div>
                  ))}
                  {results.meetings.length === 0 && <div className="text-sm text-zinc-500">No meetings found.</div>}
                </section>

                <section className="space-y-2">
                  <div className="text-xs font-semibold text-zinc-500">Tasks</div>
                  {results.tasks.slice(0, 5).map((t) => (
                    <div key={t.id} className="rounded-2xl border border-zinc-200 bg-white p-3 text-sm">
                      <div className="font-semibold">{t.title}</div>
                      <div className="mt-1 text-xs text-zinc-500">
                        Status: {t.status} • Progress: {t.progress}%
                      </div>
                    </div>
                  ))}
                  {results.tasks.length === 0 && <div className="text-sm text-zinc-500">No tasks found.</div>}
                </section>

                <section className="space-y-2">
                  <div className="text-xs font-semibold text-zinc-500">Messages</div>
                  {results.messages.slice(0, 5).map((m) => (
                    <div key={m.id} className="rounded-2xl border border-zinc-200 bg-white p-3 text-sm">
                      <div className="text-xs text-zinc-500">{new Date(m.createdAt).toLocaleString()}</div>
                      <div className="mt-1">{m.text}</div>
                    </div>
                  ))}
                  {results.messages.length === 0 && <div className="text-sm text-zinc-500">No messages found.</div>}
                </section>
              </div>
            )}
          </div>

          <div className="border-t border-zinc-200 p-4">
            <div className="flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-3 py-2 focus-within:ring-2 focus-within:ring-zinc-400 focus-within:ring-offset-1">
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
                placeholder="Ask AI: search tasks, meetings, chat…"
                className="w-full text-sm outline-none"
              />
              <button type="button" className="rounded-xl bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800">
                Search
              </button>
            </div>
            <div className="mt-2 text-xs text-zinc-500">
              Later: replace with real LLM + retrieval over summaries.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}