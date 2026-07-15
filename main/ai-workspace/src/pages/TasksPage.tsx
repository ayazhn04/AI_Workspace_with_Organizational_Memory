import { useMemo, useState } from "react";
import { useWorkspace } from "../store/workspace";
import type { TaskStatus } from "../types";

const statuses: TaskStatus[] = ["Not started", "In progress", "Blocked", "Done"];

export default function TasksPage() {
  const tasks = useWorkspace((s) => s.tasks);
  const members = useWorkspace((s) => s.members);
  const myTaskName = useWorkspace((s) => s.myTaskName);
  const setMyTaskName = useWorkspace((s) => s.setMyTaskName);
  const addTask = useWorkspace((s) => s.addTask);
  const updateTask = useWorkspace((s) => s.updateTask);
  const deleteTask = useWorkspace((s) => s.deleteTask);
  const toast = useWorkspace((s) => s.toast);
  const openDrawer = useWorkspace((s) => s.openDrawer);

  const [title, setTitle] = useState("");
  const [assigneeId, setAssigneeId] = useState<string>("TEAM");
  const [dueDate, setDueDate] = useState<string>("");
  const [onlyMine, setOnlyMine] = useState(false);

  const sorted = useMemo(() => {
    const mine = myTaskName.trim().toLowerCase();
    const list = onlyMine
      ? tasks.filter((t) => (t.assigneeName ?? "").toLowerCase() === mine)
      : tasks;
    return [...list].sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
  }, [tasks, onlyMine, myTaskName]);

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
      <div className="flex flex-col gap-1">
        <div className="text-xl font-semibold">Task Tracker</div>
        <div className="text-sm text-zinc-600">Click any row to open Task Details drawer</div>
      </div>

      {/* Quick add */}
      <div className="mt-4 grid gap-2 rounded-2xl border border-zinc-200 bg-zinc-50 p-4 md:grid-cols-12">
        <input
          className="md:col-span-6 rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none"
          placeholder="New task title…"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <select
          className="md:col-span-3 rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none"
          value={assigneeId}
          onChange={(e) => setAssigneeId(e.target.value)}
        >
          <option value="TEAM">TEAM</option>
          {members.map((m) => (
            <option key={m.id} value={m.id}>{m.name}</option>
          ))}
        </select>
        <input
          type="date"
          className="md:col-span-2 rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none"
          value={dueDate}
          onChange={(e) => setDueDate(e.target.value)}
        />
        <input
          className="md:col-span-2 rounded-2xl border border-zinc-200 bg-white px-3 py-2 text-sm outline-none"
          placeholder="My task name"
          value={myTaskName}
          onChange={(e) => setMyTaskName(e.target.value)}
        />
        <button
          className="md:col-span-1 rounded-2xl bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800"
          onClick={() => {
            if (!title.trim()) return toast("Please enter a task title");
            const selected = members.find((m) => m.id === assigneeId);
            const id = addTask({
              title: title.trim(),
              assigneeId,
              assigneeName: assigneeId === "TEAM" ? "TEAM" : selected?.name,
              dueDate: dueDate || undefined,
              source: "Manual",
              status: "Not started",
              progress: 0,
            });
            setTitle("");
            setDueDate("");
            toast("Task added");
            if (id) openDrawer({ kind: "task", id });
          }}
        >
          Add
        </button>
        <label className="md:col-span-12 mt-2 flex items-center gap-2 text-sm text-zinc-700">
          <input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} />
          Show only my tasks ({myTaskName || "set name"})
        </label>
      </div>

      <div className="mt-5 overflow-hidden rounded-2xl border border-zinc-200">
        <table className="w-full text-left text-sm">
          <thead className="bg-zinc-50 text-zinc-600">
            <tr>
              <th className="px-4 py-3 font-medium">Task</th>
              <th className="px-4 py-3 font-medium">Assignee</th>
              <th className="px-4 py-3 font-medium">Due</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Progress</th>
              <th className="px-4 py-3 font-medium">Source</th>
              <th className="px-4 py-3 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((t) => (
              <tr
                key={t.id}
                className="border-t border-zinc-200 hover:bg-zinc-50 cursor-pointer"
                onClick={() => openDrawer({ kind: "task", id: t.id })}
              >
                <td className="px-4 py-3">
                  <div className="font-semibold text-zinc-900">{t.title}</div>
                  {t.subtasks.length > 0 && (
                    <div className="mt-1 text-xs text-zinc-500">
                      Subtasks: {t.subtasks.filter((x) => x.done).length}/{t.subtasks.length}
                    </div>
                  )}
                </td>

                <td className="px-4 py-3">
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2 py-1 text-sm outline-none"
                    value={t.assigneeId}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => {
                      const next = e.target.value;
                      const selected = members.find((m) => m.id === next);
                      updateTask(t.id, { assigneeId: next, assigneeName: next === "TEAM" ? "TEAM" : selected?.name });
                    }}
                  >
                    <option value="TEAM">TEAM</option>
                    {members.map((m) => (
                      <option key={m.id} value={m.id}>{m.name}</option>
                    ))}
                  </select>
                  <div className="mt-1 text-xs text-zinc-500">{t.assigneeName ?? t.assigneeId}</div>
                </td>

                <td className="px-4 py-3">
                  <input
                    type="date"
                    className="rounded-xl border border-zinc-200 bg-white px-2 py-1 text-sm outline-none"
                    value={t.dueDate ?? ""}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => updateTask(t.id, { dueDate: e.target.value || undefined })}
                  />
                </td>

                <td className="px-4 py-3">
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2 py-1 text-sm outline-none"
                    value={t.status}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => updateTask(t.id, { status: e.target.value as TaskStatus })}
                  >
                    {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </td>

                <td className="px-4 py-3">
                  <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={t.progress}
                      onChange={(e) => updateTask(t.id, { progress: Number(e.target.value) })}
                      className="w-28"
                    />
                    <span className="text-xs text-zinc-600">{t.progress}%</span>
                  </div>
                </td>

                <td className="px-4 py-3">
                  <span
                    className={`rounded-full border px-2 py-1 text-xs ${
                      t.source === "AI"
                        ? "border-amber-200 bg-amber-50 text-amber-800"
                        : "border-zinc-200 bg-zinc-100 text-zinc-700"
                    }`}
                  >
                    {t.source}
                  </span>
                </td>

                <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                  <button
                    className="rounded-xl border border-zinc-200 px-2 py-1 text-xs hover:bg-zinc-50"
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteTask(t.id);
                    }}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}

            {sorted.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-sm text-zinc-500">No tasks yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
