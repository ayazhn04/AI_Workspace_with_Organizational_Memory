import { useMemo, useState } from "react";
import { useWorkspace } from "../store/workspace";

type Tab = "Summary" | "Decisions" | "Tasks" | "Notes";

export default function MeetingsPage() {
  const meetings = useWorkspace((s) => s.meetings);
  const selectedMeetingId = useWorkspace((s) => s.selectedMeetingId);
  const selectMeeting = useWorkspace((s) => s.selectMeeting);
  const addMeetingTasksToTracker = useWorkspace((s) => s.addMeetingTasksToTracker);
  const extractMeetingTasksToDraft = useWorkspace((s) => s.extractMeetingTasksToDraft);
  const toast = useWorkspace((s) => s.toast);
  const openDrawer = useWorkspace((s) => s.openDrawer);

  const [tab, setTab] = useState<Tab>("Summary");
  const [search, setSearch] = useState("");

  const filteredMeetings = useMemo(
    () =>
      search.trim()
        ? meetings.filter(
            (m) =>
              m.title.toLowerCase().includes(search.toLowerCase()) ||
              m.summary.toLowerCase().includes(search.toLowerCase())
          )
        : meetings,
    [meetings, search]
  );

  const selected = useMemo(
    () => meetings.find((m) => m.id === selectedMeetingId) ?? meetings[0],
    [meetings, selectedMeetingId]
  );
  const selectedFromFiltered = filteredMeetings.find((m) => m.id === selectedMeetingId) ?? filteredMeetings[0];

  const draft = selected ? extractMeetingTasksToDraft() : [];

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <div className="lg:col-span-4">
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-semibold">Meeting archive</div>
              <div className="text-xs text-zinc-500">Consistent format + click to open</div>
            </div>
            <button
              className="rounded-xl border border-zinc-200 px-3 py-2 text-sm hover:bg-zinc-50"
              onClick={() => toast("Use Upload button in top bar")}
            >
              Tips
            </button>
          </div>

          <div className="mt-3">
            <input
              type="search"
              placeholder="Search meetings…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none placeholder:text-zinc-400 focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
            />
          </div>
          <div className="mt-4 space-y-2">
            {filteredMeetings.length === 0 && (
              <div className="rounded-2xl border border-dashed border-zinc-200 bg-zinc-50 p-6 text-center text-sm text-zinc-500">
                {search ? "No meetings match your search." : "No meetings yet. Use Upload in the top bar to add one."}
              </div>
            )}
            {filteredMeetings.map((m) => {
              const isActive = m.id === selectedFromFiltered?.id;
              return (
                <button
                  key={m.id}
                  onClick={() => {
                    selectMeeting(m.id);
                    openDrawer({ kind: "meeting", id: m.id });
                  }}
                  className={`w-full rounded-2xl border p-3 text-left transition ${
                    isActive ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200 bg-zinc-50 hover:bg-zinc-100"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="text-sm font-semibold">{m.title}</div>
                    <span className={`text-xs ${isActive ? "text-white/70" : "text-zinc-500"}`}>
                      {new Date(m.startAt).toLocaleDateString()}
                    </span>
                  </div>
                  <div className={`mt-2 text-xs ${isActive ? "text-white/75" : "text-zinc-500"} line-clamp-2`}>
                    {m.summary}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="lg:col-span-8">
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
          {filteredMeetings.length === 0 || !selected ? (
            <div className="rounded-2xl border border-dashed border-zinc-200 bg-zinc-50 p-8 text-center text-sm text-zinc-500">
              Select a meeting from the list or upload a new one.
            </div>
          ) : (
          <>
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-xs font-medium text-zinc-500">
                {new Date(selected.startAt).toLocaleString()} • {selected.durationMin} min
              </div>
              <div className="text-xl font-semibold">{selected.title}</div>
            </div>

            <div className="flex gap-2">
              <button
                className="rounded-2xl border border-zinc-200 bg-white px-4 py-2 text-sm font-medium hover:bg-zinc-50"
                onClick={() => toast(`Extracted ${draft.length} tasks (preview below)`)}
              >
                Extract preview
              </button>
              <button
                className="rounded-2xl bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800"
                onClick={addMeetingTasksToTracker}
              >
                Add all to tracker
              </button>
            </div>
          </div>

          {/* Tabs */}
          <div className="mt-4 flex flex-wrap gap-2">
            {(["Summary", "Decisions", "Tasks", "Notes"] as Tab[]).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`rounded-full px-3 py-1.5 text-sm border ${
                  tab === t ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200 bg-white hover:bg-zinc-50"
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="mt-4">
            {tab === "Summary" && (
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
                <div className="text-sm font-semibold">Summary</div>
                <p className="mt-2 text-sm text-zinc-700">{selected.summary}</p>
              </div>
            )}

            {tab === "Decisions" && (
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
                <div className="text-sm font-semibold">Decisions</div>
                <ul className="mt-2 space-y-2 text-sm text-zinc-700">
                  {selected.decisions.map((d) => (
                    <li key={d} className="rounded-xl bg-white p-2 border border-zinc-200">{d}</li>
                  ))}
                </ul>
              </div>
            )}

            {tab === "Notes" && (
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
                <div className="text-sm font-semibold">Full notes</div>
                <pre className="mt-2 whitespace-pre-wrap text-sm text-zinc-700">{selected.notes}</pre>
              </div>
            )}

            {tab === "Tasks" && (
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-sm font-semibold">Extracted tasks (preview)</div>
                    <div className="text-xs text-zinc-500">Click a task in tracker to edit details</div>
                  </div>
                </div>

                <div className="mt-3 space-y-2">
                  {draft.map((t) => (
                    <div key={t.id} className="rounded-2xl border border-zinc-200 bg-white p-3">
                      <div className="text-sm font-semibold">{t.title}</div>
                      <div className="mt-1 text-xs text-zinc-500">
                        Assignee: {t.assigneeId} {t.dueDate ? `• Due: ${t.dueDate}` : ""}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
          </>
          )}
        </div>
      </div>
    </div>
  );
}