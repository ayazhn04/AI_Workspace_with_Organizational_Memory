import { X } from "lucide-react";
import { useMemo, useState } from "react";
import { useWorkspace } from "../store/workspace";
import type { TaskStatus } from "../types";

const statuses: TaskStatus[] = ["Not started", "In progress", "Blocked", "Done"];

export default function DetailsDrawer() {
  const drawer = useWorkspace((s) => s.drawer);
  const closeDrawer = useWorkspace((s) => s.closeDrawer);

  const tasks = useWorkspace((s) => s.tasks);
  const meetings = useWorkspace((s) => s.meetings);
  const messages = useWorkspace((s) => s.messages);
  const members = useWorkspace((s) => s.members);

  const updateTask = useWorkspace((s) => s.updateTask);
  const deleteTask = useWorkspace((s) => s.deleteTask);
  const addMeetingTasksToTracker = useWorkspace((s) => s.addMeetingTasksToTracker);
  const selectMeeting = useWorkspace((s) => s.selectMeeting);

  const addSubtask = useWorkspace((s) => s.addSubtask);
  const toggleSubtask = useWorkspace((s) => s.toggleSubtask);
  const addComment = useWorkspace((s) => s.addComment);

  const [subText, setSubText] = useState("");
  const [commentText, setCommentText] = useState("");

  const isOpen = drawer.kind !== "none";

  const task = useMemo(
    () => (drawer.kind === "task" ? tasks.find((t) => t.id === drawer.id) : undefined),
    [drawer, tasks]
  );
  const meeting = useMemo(
    () => (drawer.kind === "meeting" ? meetings.find((m) => m.id === drawer.id) : undefined),
    [drawer, meetings]
  );
  const message = useMemo(
    () => (drawer.kind === "message" ? messages.find((m) => m.id === drawer.id) : undefined),
    [drawer, messages]
  );

  return (
    <div className={`fixed inset-0 z-50 ${isOpen ? "pointer-events-auto" : "pointer-events-none"}`}>
      <div onClick={closeDrawer} className={`absolute inset-0 bg-black/30 transition ${isOpen ? "opacity-100" : "opacity-0"}`} />
      <div className={`absolute right-0 top-0 h-full w-full max-w-md bg-white shadow-2xl transition-transform ${isOpen ? "translate-x-0" : "translate-x-full"}`}>
        <div className="flex items-center justify-between border-b border-zinc-200 p-4">
          <div>
            <div className="text-sm font-semibold">
              {drawer.kind === "task" ? "Task Details" : drawer.kind === "meeting" ? "Meeting Details" : "Message Details"}
            </div>
            <div className="text-xs text-zinc-500">Edit in place</div>
          </div>
          <button onClick={closeDrawer} className="rounded-xl p-2 hover:bg-zinc-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="h-[calc(100%-64px)] overflow-auto p-4">
          {/* TASK */}
          {drawer.kind === "task" && task && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3">
                <input
                  value={task.title}
                  onChange={(e) => updateTask(task.id, { title: e.target.value })}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm font-semibold outline-none focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
                />
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-zinc-500">
                  <span>Source: {task.source}</span>
                  {task.source === "AI" && (
                    <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">Needs review</span>
                  )}
                  <span>Created: {new Date(task.createdAt).toLocaleString()}</span>
                </div>
                <textarea
                  value={task.description ?? ""}
                  onChange={(e) => updateTask(task.id, { description: e.target.value })}
                  rows={2}
                  placeholder="Description…"
                  className="mt-2 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
                />
              </div>

              <div className="grid gap-3">
                <label className="text-xs font-semibold text-zinc-600">Assignee</label>
                <select
                  className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
                  value={task.assigneeId}
                  onChange={(e) => {
                    const next = e.target.value;
                    const selected = members.find((m) => m.id === next);
                    updateTask(task.id, { assigneeId: next, assigneeName: next === "TEAM" ? "TEAM" : selected?.name });
                  }}
                >
                  <option value="TEAM">TEAM</option>
                  {members.map((m) => (
                    <option key={m.id} value={m.id}>{m.name}</option>
                  ))}
                </select>

                <label className="text-xs font-semibold text-zinc-600">Due date</label>
                <input
                  type="date"
                  className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
                  value={task.dueDate ?? ""}
                  onChange={(e) => updateTask(task.id, { dueDate: e.target.value || undefined })}
                />

                <label className="text-xs font-semibold text-zinc-600">Status</label>
                <select
                  className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-zinc-400 focus:ring-offset-1"
                  value={task.status}
                  onChange={(e) => updateTask(task.id, { status: e.target.value as TaskStatus })}
                >
                  {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>

                <label className="text-xs font-semibold text-zinc-600">Progress</label>
                <div className="flex items-center gap-3">
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={task.progress}
                    onChange={(e) => updateTask(task.id, { progress: Number(e.target.value) })}
                    className="w-full"
                  />
                  <div className="w-12 text-right text-sm text-zinc-700">{task.progress}%</div>
                </div>
              </div>

              {/* Subtasks */}
              <div className="rounded-2xl border border-zinc-200 bg-white p-3">
                <div className="text-sm font-semibold">Subtasks</div>
                <div className="mt-2 flex gap-2">
                  <input
                    value={subText}
                    onChange={(e) => setSubText(e.target.value)}
                    placeholder="Add subtask…"
                    className="w-full rounded-2xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm outline-none"
                  />
                  <button
                    className="rounded-2xl bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800"
                    onClick={() => {
                      if (!subText.trim()) return;
                      addSubtask(task.id, subText);
                      setSubText("");
                    }}
                  >
                    Add
                  </button>
                </div>

                <div className="mt-3 space-y-2">
                  {task.subtasks.length === 0 && <div className="text-sm text-zinc-500">No subtasks yet.</div>}
                  {task.subtasks.map((st) => (
                    <button
                      key={st.id}
                      onClick={() => toggleSubtask(task.id, st.id)}
                      className="w-full rounded-2xl border border-zinc-200 bg-zinc-50 p-2 text-left text-sm hover:bg-zinc-100"
                    >
                      <span className={st.done ? "line-through text-zinc-500" : "text-zinc-800"}>{st.text}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Comments */}
              <div className="rounded-2xl border border-zinc-200 bg-white p-3">
                <div className="text-sm font-semibold">Comments</div>
                <div className="mt-2 flex gap-2">
                  <input
                    value={commentText}
                    onChange={(e) => setCommentText(e.target.value)}
                    placeholder="Write a comment…"
                    className="w-full rounded-2xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm outline-none"
                  />
                  <button
                    className="rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm hover:bg-zinc-50"
                    onClick={() => {
                      if (!commentText.trim()) return;
                      addComment(task.id, commentText);
                      setCommentText("");
                    }}
                  >
                    Send
                  </button>
                </div>

                <div className="mt-3 space-y-2">
                  {task.comments.length === 0 && <div className="text-sm text-zinc-500">No comments yet.</div>}
                  {task.comments.map((c) => (
                    <div key={c.id} className="rounded-2xl border border-zinc-200 bg-zinc-50 p-2">
                      <div className="text-xs text-zinc-500">{c.authorId} • {new Date(c.createdAt).toLocaleString()}</div>
                      <div className="mt-1 text-sm text-zinc-800">{c.text}</div>
                    </div>
                  ))}
                </div>
              </div>

              <button
                onClick={() => deleteTask(task.id)}
                className="w-full rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm hover:bg-zinc-50"
              >
                Delete task
              </button>
            </div>
          )}

          {/* MEETING */}
          {drawer.kind === "meeting" && meeting && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3">
                <div className="text-sm font-semibold">{meeting.title}</div>
                <div className="mt-1 text-xs text-zinc-500">
                  {new Date(meeting.startAt).toLocaleString()} • {meeting.durationMin} min
                </div>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-3">
                <div className="text-xs font-semibold text-zinc-500">Summary</div>
                <div className="mt-2 text-sm text-zinc-700">{meeting.summary}</div>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-3">
                <div className="text-xs font-semibold text-zinc-500">Full notes</div>
                <pre className="mt-2 whitespace-pre-wrap text-sm text-zinc-700">{meeting.notes}</pre>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-3">
                <div className="text-xs font-semibold text-zinc-500">Decisions</div>
                <ul className="mt-2 list-disc pl-5 text-sm text-zinc-700">
                  {meeting.decisions.map((d) => <li key={d}>{d}</li>)}
                </ul>
              </div>

              <button
                className="w-full rounded-2xl bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800"
                onClick={() => {
                  selectMeeting(meeting.id);
                  addMeetingTasksToTracker();
                }}
              >
                Add extracted tasks to tracker
              </button>
            </div>
          )}

          {/* MESSAGE */}
          {drawer.kind === "message" && message && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-3">
                <div className="text-xs text-zinc-500">{new Date(message.createdAt).toLocaleString()}</div>
                <div className="mt-1 text-sm font-semibold">{message.senderId}</div>
                <div className="mt-2 text-sm text-zinc-700">{message.text}</div>
              </div>
              <div className="rounded-2xl border border-zinc-200 bg-white p-3 text-sm text-zinc-600">
                Later: “Jump to chat” + context.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
