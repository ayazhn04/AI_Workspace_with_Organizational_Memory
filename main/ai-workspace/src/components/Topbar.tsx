import { Menu, Search, Sparkles, Upload } from "lucide-react";
import { useState } from "react";
import { useWorkspace } from "../store/workspace";

export default function Topbar({
  onOpenAI,
  onOpenUpload,
  onOpenMobileMenu,
}: {
  onOpenAI: () => void;
  onOpenUpload: () => void;
  onOpenMobileMenu: () => void;
}) {
  const [q, setQ] = useState("");
  const searchAll = useWorkspace((s) => s.searchAll);
  const toast = useWorkspace((s) => s.toast);
  const setCmdOpen = useWorkspace((s) => s.setCmdOpen);

  function onSearchEnter() {
    const res = searchAll(q);
    toast(`Found: ${res.meetings.length} meetings, ${res.tasks.length} tasks, ${res.messages.length} messages`);
  }

  return (
    <header className="sticky top-0 z-10 border-b border-zinc-200 bg-white/70 backdrop-blur">
      <div className="mx-auto flex w-full max-w-7xl items-center gap-3 px-5 py-3">
        <button
          className="md:hidden rounded-xl border border-zinc-200 bg-white p-2 hover:bg-zinc-50"
          onClick={onOpenMobileMenu}
          aria-label="Open menu"
        >
          <Menu size={18} />
        </button>

        <div className="text-lg font-semibold">Workspace</div>

        <div className="ml-auto flex w-full max-w-xl items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-3 py-2 shadow-sm">
          <Search size={16} className="text-zinc-500" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && onSearchEnter()}
            placeholder="Search meetings, tasks, decisions… (⌘K)"
            className="w-full bg-transparent text-sm outline-none placeholder:text-zinc-400"
          />
        </div>

        <button
          onClick={() => setCmdOpen(true)}
          className="hidden md:inline-flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-4 py-2 text-sm font-medium hover:bg-zinc-50"
        >
          ⌘K
        </button>

        <button
          onClick={onOpenUpload}
          className="inline-flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-4 py-2 text-sm font-medium hover:bg-zinc-50"
        >
          <Upload size={16} />
          Upload
        </button>

        <button
          onClick={onOpenAI}
          className="inline-flex items-center gap-2 rounded-2xl bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800"
        >
          <Sparkles size={16} />
          Ask AI
        </button>
      </div>
    </header>
  );
}