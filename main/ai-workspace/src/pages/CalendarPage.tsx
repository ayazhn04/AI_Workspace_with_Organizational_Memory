import { useMemo, useState } from "react";
import {
  format,
  startOfMonth,
  endOfMonth,
  startOfWeek,
  endOfWeek,
  eachDayOfInterval,
  isSameMonth,
  isSameDay,
  addMonths,
  subMonths,
} from "date-fns";
import { useWorkspace } from "../store/workspace";
import type { CalendarEvent as EventType } from "../types";

const QYZ_TZ = "Asia/Qyzylorda";
const qyzDayFmt = new Intl.DateTimeFormat("en-CA", {
  timeZone: QYZ_TZ,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
const qyzTimeFmt = new Intl.DateTimeFormat("en-GB", {
  timeZone: QYZ_TZ,
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function eventDateKey(e: EventType): string {
  const d = new Date(e.startAt);
  return qyzDayFmt.format(d);
}

export default function CalendarPage() {
  const filters = useWorkspace((s) => s.calendarFilters);
  const setFilters = useWorkspace((s) => s.setCalendarFilters);
  const myTaskName = useWorkspace((s) => s.myTaskName);
  const setMyTaskName = useWorkspace((s) => s.setMyTaskName);
  const events = useWorkspace((s) => s.events);
  const openDrawer = useWorkspace((s) => s.openDrawer);
  const [monthStart, setMonthStart] = useState(() => startOfMonth(new Date()));

  const visible = useMemo(() => {
    return events.filter((e) => {
      if (filters.deadlinesOnly && e.type !== "task") return false;
      if (e.type === "event" && !filters.showEvents) return false;
      if (e.type === "meeting" && !filters.showMeetings) return false;
      if (e.type === "task") {
        const mine = myTaskName.trim().toLowerCase();
        const assignee = (e.assigneeName ?? "").toLowerCase();
        const isMine = mine && assignee === mine;
        const isTeam = !assignee || assignee === "team" || e.ownerId === "TEAM";
        if (isMine && !filters.showMyTasks) return false;
        if (isTeam && !filters.showTeamTasks) return false;
        if (!isMine && !isTeam && !filters.showTeamTasks && !filters.showMyTasks) return false;
      }
      return true;
    });
  }, [events, filters, myTaskName]);

  const eventsByDay = useMemo(() => {
    const map: Record<string, EventType[]> = {};
    for (const e of visible) {
      const key = eventDateKey(e);
      if (!map[key]) map[key] = [];
      map[key].push(e);
    }
    for (const k of Object.keys(map)) {
      map[k].sort((a, b) => (a.startAt > b.startAt ? 1 : -1));
    }
    return map;
  }, [visible]);

  const monthDays = useMemo(() => {
    const start = startOfWeek(startOfMonth(monthStart), { weekStartsOn: 1 });
    const end = endOfWeek(endOfMonth(monthStart), { weekStartsOn: 1 });
    return eachDayOfInterval({ start, end });
  }, [monthStart]);

  const weekDayLabels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <div className="lg:col-span-3">
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
          <div className="text-sm font-semibold">Filters</div>
          <div className="mt-3 space-y-2 text-sm text-zinc-700">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-500">My task name</label>
              <input
                value={myTaskName}
                onChange={(e) => setMyTaskName(e.target.value)}
                className="w-full rounded-xl border border-zinc-200 bg-white px-2 py-1.5 text-sm"
                placeholder="Your name"
              />
            </div>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.showMyTasks}
                onChange={(e) => setFilters({ showMyTasks: e.target.checked })}
                className="h-4 w-4"
              />
              My tasks
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.showTeamTasks}
                onChange={(e) => setFilters({ showTeamTasks: e.target.checked })}
                className="h-4 w-4"
              />
              Team tasks
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.showMeetings}
                onChange={(e) => setFilters({ showMeetings: e.target.checked })}
                className="h-4 w-4"
              />
              Meetings
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.showEvents}
                onChange={(e) => setFilters({ showEvents: e.target.checked })}
                className="h-4 w-4"
              />
              Events
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={filters.deadlinesOnly}
                onChange={(e) => setFilters({ deadlinesOnly: e.target.checked })}
                className="h-4 w-4"
              />
              Deadlines only
            </label>
          </div>
        </div>
      </div>

      <div className="lg:col-span-9">
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-xl font-semibold">Calendar</div>
              <div className="text-sm text-zinc-600">Tasks, meetings, and events by day</div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMonthStart((m) => subMonths(m, 1))}
                className="rounded-xl border border-zinc-200 px-3 py-2 text-sm font-medium hover:bg-zinc-50"
              >
                Previous
              </button>
              <span className="min-w-[140px] text-center text-sm font-medium">
                {format(monthStart, "MMMM yyyy")}
              </span>
              <button
                type="button"
                onClick={() => setMonthStart((m) => addMonths(m, 1))}
                className="rounded-xl border border-zinc-200 px-3 py-2 text-sm font-medium hover:bg-zinc-50"
              >
                Next
              </button>
            </div>
          </div>

          <div className="mt-5 grid grid-cols-7 gap-px rounded-xl border border-zinc-200 bg-zinc-200">
            {weekDayLabels.map((d) => (
              <div key={d} className="bg-zinc-50 px-2 py-2 text-center text-xs font-semibold text-zinc-600">
                {d}
              </div>
            ))}
            {monthDays.map((day) => {
              const key = qyzDayFmt.format(day);
              const dayEvents = eventsByDay[key] ?? [];
              const isCurrentMonth = isSameMonth(day, monthStart);
              const isToday = isSameDay(day, new Date());
              return (
                <div
                  key={key}
                  className={`min-h-[100px] bg-white p-2 ${
                    !isCurrentMonth ? "text-zinc-400" : ""
                  }`}
                >
                  <div
                    className={`mb-1 text-right text-sm ${
                      isToday ? "font-semibold text-zinc-900" : "text-zinc-600"
                    }`}
                  >
                    {format(day, "d")}
                  </div>
                  <div className="space-y-1">
                    {dayEvents.slice(0, 3).map((i) => (
                      <button
                        type="button"
                        key={i.id}
                        onClick={() => {
                          if (i.taskId) openDrawer({ kind: "task", id: i.taskId });
                          else if (i.meetingId) openDrawer({ kind: "meeting", id: i.meetingId });
                        }}
                        className="w-full rounded border border-zinc-200 bg-zinc-50 p-1.5 text-left text-[11px] transition hover:bg-zinc-100"
                      >
                        <span className="font-medium">
                          {qyzTimeFmt.format(new Date(i.startAt))}
                        </span>
                        <span className="ml-1 inline-block max-w-[130px] align-bottom truncate text-zinc-700">
                          {i.title}
                        </span>
                      </button>
                    ))}
                    {dayEvents.length > 3 && (
                      <div className="text-[11px] text-zinc-500">
                        +{dayEvents.length - 3} more
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          {visible.length === 0 && (
            <div className="mt-4 rounded-2xl border border-dashed border-zinc-200 bg-zinc-50 p-4 text-center text-sm text-zinc-500">
              No events this month yet.
            </div>
          )}
          <div className="mt-4 text-xs text-zinc-500">
            Calendar shows tasks (deadlines), meetings, and events.
          </div>
        </div>
      </div>
    </div>
  );
}
