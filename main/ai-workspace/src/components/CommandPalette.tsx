import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useWorkspace } from "../store/workspace";

export default function CommandPalette() {
  const nav = useNavigate();
  const cmdOpen = useWorkspace((s) => s.cmdOpen);
  const setCmdOpen = useWorkspace((s) => s.setCmdOpen);
  const cmdQuery = useWorkspace((s) => s.cmdQuery);
  const setCmdQuery = useWorkspace((s) => s.setCmdQuery);
  const getItems = useWorkspace((s) => s.getCommandItems);
  const openDrawer = useWorkspace((s) => s.openDrawer);
  const addTask = useWorkspace((s) => s.addTask);
  const toast = useWorkspace((s) => s.toast);

  const items = getItems().slice(0, 10);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const isCmdK = (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k";
      if (isCmdK) {
        e.preventDefault();
        setCmdOpen(true);
      }
      if (e.key === "Escape") {
        if (cmdOpen) {
          e.preventDefault();
          setCmdOpen(false);
        }
        return;
      }
      const inInput = document.activeElement instanceof HTMLInputElement ||
        document.activeElement instanceof HTMLTextAreaElement ||
        document.activeElement instanceof HTMLSelectElement;
      if (!cmdOpen && e.key.toLowerCase() === "n" && !inInput) {
        e.preventDefault();
        const id = addTask({ title: "New task", source: "Manual", assigneeId: "TEAM", status: "Not started", progress: 0 });
        toast("Created new task");
        openDrawer({ kind: "task", id });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [cmdOpen, setCmdOpen, addTask, openDrawer, toast]);

  if (!cmdOpen) return null;

  return (
    <div className="fixed inset-0 z-[70]">
      <div className="absolute inset-0 bg-black/30" onClick={() => setCmdOpen(false)} />
      <div className="absolute left-1/2 top-24 w-[95%] max-w-2xl -translate-x-1/2 rounded-2xl border border-zinc-200 bg-white shadow-2xl">
        <div className="border-b border-zinc-200 p-3">
          <input
            autoFocus
            value={cmdQuery}
            onChange={(e) => setCmdQuery(e.target.value)}
            placeholder="Search or type a command…"
            className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm outline-none"
          />
          <div className="mt-2 text-xs text-zinc-500">
            Shortcuts: <span className="font-semibold">⌘K</span> command palette • <span className="font-semibold">N</span> new task
          </div>
        </div>

        <div className="max-h-[420px] overflow-auto p-2">
          {items.map((it) => (
            <button
              key={it.id}
              className="w-full rounded-xl border border-transparent p-3 text-left hover:border-zinc-200 hover:bg-zinc-50"
              onClick={() => {
                if (it.kind === "nav" && it.href) {
                  nav(it.href);
                  setCmdOpen(false);
                  return;
                }
                if (it.kind === "task" && it.entityId) {
                  openDrawer({ kind: "task", id: it.entityId });
                  setCmdOpen(false);
                  return;
                }
                if (it.kind === "meeting" && it.entityId) {
                  openDrawer({ kind: "meeting", id: it.entityId });
                  setCmdOpen(false);
                }
              }}
            >
              <div className="text-sm font-semibold">{it.label}</div>
              {it.hint && <div className="mt-1 text-xs text-zinc-500">{it.hint}</div>}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}