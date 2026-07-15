import { useMemo } from "react";
import { useWorkspace } from "../store/workspace";

export default function DashboardPage() {
  const tasks = useWorkspace((s) => s.tasks);
  const openDrawer = useWorkspace((s) => s.openDrawer);

  // Derive from tasks in useMemo so we don't get new refs every render (avoids infinite loop)
  const stats = useMemo(() => useWorkspace.getState().getStats(), [tasks]);
  const dueSoon = useMemo(() => useWorkspace.getState().getDueSoonTasks(), [tasks]);
  const overdue = useMemo(() => useWorkspace.getState().getOverdueTasks(), [tasks]);

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="text-xl font-semibold">Dashboard</div>
        <div className="text-sm text-zinc-600">Team health at a glance</div>

        <div className="mt-4 grid gap-3 md:grid-cols-5">
          {[
            ["Total tasks", stats.total],
            ["Done", stats.done],
            ["Blocked", stats.blocked],
            ["Overdue", stats.overdue],
            ["Due soon (48h)", stats.dueSoon],
          ].map(([label, val]) => (
            <div key={label} className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
              <div className="text-xs font-medium text-zinc-500">{label}</div>
              <div className="mt-1 text-2xl font-semibold">{val as number}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-semibold">Due soon</div>
              <div className="text-xs text-zinc-500">Next 48 hours</div>
            </div>
          </div>

          <div className="mt-3 space-y-2">
            {dueSoon.length === 0 && <div className="text-sm text-zinc-500">No urgent tasks.</div>}
            {dueSoon.map((t) => (
              <button
                key={t.id}
                onClick={() => openDrawer({ kind: "task", id: t.id })}
                className="w-full rounded-2xl border border-zinc-200 bg-zinc-50 p-3 text-left hover:bg-zinc-100"
              >
                <div className="text-sm font-semibold">{t.title}</div>
                <div className="mt-1 text-xs text-zinc-600">
                  Due: {t.dueDate} • Status: {t.status} • {t.progress}%
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-semibold">Overdue</div>
              <div className="text-xs text-zinc-500">Needs attention</div>
            </div>
          </div>

          <div className="mt-3 space-y-2">
            {overdue.length === 0 && <div className="text-sm text-zinc-500">No overdue tasks 🎉</div>}
            {overdue.map((t) => (
              <button
                key={t.id}
                onClick={() => openDrawer({ kind: "task", id: t.id })}
                className="w-full rounded-2xl border border-zinc-200 bg-zinc-50 p-3 text-left hover:bg-zinc-100"
              >
                <div className="text-sm font-semibold">{t.title}</div>
                <div className="mt-1 text-xs text-zinc-600">
                  Due: {t.dueDate} • Status: {t.status} • {t.progress}%
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="text-sm font-semibold">Quick tips</div>
        <ul className="mt-2 list-disc pl-5 text-sm text-zinc-700">
          <li>Press <b>⌘K</b> to search tasks/meetings and navigate.</li>
          <li>Press <b>N</b> to create a new task instantly.</li>
          <li>Chat creates AI suggestions; apply them from the panel.</li>
          <li>Upload meeting shows pipeline and creates a new meeting.</li>
        </ul>
      </div>
    </div>
  );
}