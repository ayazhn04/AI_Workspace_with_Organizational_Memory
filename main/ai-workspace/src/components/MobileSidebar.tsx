import { X } from "lucide-react";
import { NavLink } from "react-router-dom";

export default function MobileSidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null;

  const link = "block rounded-xl px-3 py-2 text-sm hover:bg-zinc-50";
  return (
    <div className="fixed inset-0 z-[65] md:hidden">
      <div className="absolute inset-0 bg-black/30" onClick={onClose} />
      <div className="absolute left-0 top-0 h-full w-80 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-zinc-200 p-4">
          <div>
            <div className="text-sm font-semibold">Team AI Workspace</div>
            <div className="text-xs text-zinc-500">Mobile menu</div>
          </div>
          <button onClick={onClose} className="rounded-xl p-2 hover:bg-zinc-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <nav className="p-3 space-y-1">
          <NavLink to="/dashboard" onClick={onClose} className={link}>Dashboard</NavLink>
          <NavLink to="/meetings" onClick={onClose} className={link}>Meetings</NavLink>
          <NavLink to="/tasks" onClick={onClose} className={link}>Tasks</NavLink>
          <NavLink to="/calendar" onClick={onClose} className={link}>Calendar</NavLink>
          <NavLink to="/chat" onClick={onClose} className={link}>Chat</NavLink>
        </nav>
      </div>
    </div>
  );
}