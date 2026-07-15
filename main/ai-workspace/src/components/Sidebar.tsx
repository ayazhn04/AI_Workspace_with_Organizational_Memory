import { NavLink } from "react-router-dom";
import { CalendarDays, CheckSquare, MessagesSquare, NotebookText, LayoutDashboard } from "lucide-react";

const linkBase = "flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition";
const inactive = "text-zinc-600 hover:bg-white hover:text-zinc-900";
const active = "bg-white text-zinc-900 shadow-sm border border-zinc-200";

export default function Sidebar() {
  return (
    <aside className="sticky top-0 hidden h-screen w-72 flex-col border-r border-zinc-200 bg-zinc-100/60 p-4 md:flex">
      <div className="flex items-center gap-2">
        <div className="h-9 w-9 rounded-2xl bg-zinc-900" />
        <div>
          <div className="text-sm font-semibold leading-4">Team AI Workspace</div>
          <div className="text-xs text-zinc-500">Team workspace</div>
        </div>
      </div>

      <div className="mt-5 rounded-2xl border border-zinc-200 bg-white p-3">
        <div className="text-xs font-medium text-zinc-500">Project</div>
        <div className="mt-1 flex items-center justify-between">
          <div className="text-sm font-semibold">Workspace</div>
          <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600">Active</span>
        </div>
      </div>

      <nav className="mt-5 flex flex-1 flex-col gap-1">
        <NavLink to="/dashboard" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>
          <LayoutDashboard size={18} />
          Dashboard
        </NavLink>

        <NavLink to="/meetings" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>
          <NotebookText size={18} />
          Meetings
        </NavLink>

        <NavLink to="/tasks" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>
          <CheckSquare size={18} />
          Task Tracker
        </NavLink>

        <NavLink to="/calendar" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>
          <CalendarDays size={18} />
          Calendar
        </NavLink>

        <NavLink to="/chat" className={({ isActive }) => `${linkBase} ${isActive ? active : inactive}`}>
          <MessagesSquare size={18} />
          Chat
        </NavLink>
      </nav>

      <div className="mt-4 rounded-2xl border border-zinc-200 bg-white p-3">
        <div className="text-xs font-medium text-zinc-500">Shortcuts</div>
        <div className="mt-1 text-sm text-zinc-700">⌘K Search • N New task</div>
      </div>
    </aside>
  );
}