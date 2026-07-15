import { create } from "zustand";
import { nanoid } from "nanoid";
import {
  addMinutes,
  formatISO,
  differenceInHours,
  differenceInDays,
} from "date-fns";
import type {
  CalendarEvent,
  Chat,
  Meeting,
  Member,
  Message,
  Task,
  TaskStatus,
  Subtask,
  TaskComment,
} from "../types";
import * as mock from "../data/mock";
import {
  api,
  backendItemToCalendarEvent,
  backendMeetingToMeeting,
  backendItemToTask,
  taskToDeadlineEvent,
  type BackendSuggestionEvent,
  type BackendSuggestionTask,
} from "../api/client";

type Toast = { id: string; text: string };

type Filters = {
  showMyTasks: boolean;
  showTeamTasks: boolean;
  showMeetings: boolean;
  showEvents: boolean;
  deadlinesOnly: boolean;
};

export type SuggestionType =
  | "ADD_TASK"
  | "SET_DEADLINE"
  | "SCHEDULE_EVENT"
  | "RISK_ALERT";

export type Suggestion = {
  id: string;
  type: SuggestionType;
  title: string;
  detail: string;
  createdAt: string;
  payload:
    | { kind: "task"; task: Partial<Task> & Pick<Task, "title"> }
    | { kind: "deadline"; taskId: string; dueDate: string }
    | { kind: "event"; event: Omit<CalendarEvent, "id"> }
    | { kind: "risk"; taskId: string }
    | { kind: "backend_task"; messageId: number; task: BackendSuggestionTask }
    | { kind: "backend_event"; messageId: number; event: BackendSuggestionEvent };
  status: "pending" | "applied" | "dismissed";
};

type UploadJob = {
  id: string;
  filename: string;
  status:
    | "idle"
    | "uploading"
    | "transcribing"
    | "summarizing"
    | "extracting"
    | "done";
  progress: number;
  createdAt: string;
  meetingIdCreated?: string;
};

type DrawerView =
  | { kind: "none" }
  | { kind: "task"; id: string }
  | { kind: "meeting"; id: string }
  | { kind: "message"; id: string };

type CommandItem = {
  id: string;
  label: string;
  hint?: string;
  kind: "nav" | "task" | "meeting";
  href?: string;
  entityId?: string;
};

type WorkspaceState = {
  meId: string;
  myTaskName: string;
  serverBootId: string | null;
  serverStartedAt: string | null;
  apiReady: boolean;
  apiLoading: boolean;
  apiError: string | null;
  wsConnected: boolean;
  lastWsMessageType: string | null;

  members: Member[];
  chats: Chat[];
  messages: Message[];
  meetings: Meeting[];
  tasks: Task[];
  events: CalendarEvent[];

  selectedChatId: string;
  selectedMeetingId: string;

  calendarFilters: Filters;

  toasts: Toast[];

  drawer: DrawerView;
  suggestions: Suggestion[];
  uploadJobs: UploadJob[];

  loadFromApi: () => Promise<void>;
  syncServerMeta: (meta: { boot_id: string; started_at: string }) => void;
  clearForNewBoot: () => void;
  setMyTaskName: (name: string) => void;
  connectRealtime: () => void;
  disconnectRealtime: () => void;

  // Command palette
  cmdOpen: boolean;
  cmdQuery: string;

  // actions
  selectChat: (id: string) => void;
  sendMessage: (text: string) => void;

  selectMeeting: (id: string) => void;
  extractMeetingTasksToDraft: () => Task[];
  addMeetingTasksToTracker: () => void;

  addTask: (partial: Pick<Task, "title"> & Partial<Task>) => string;
  updateTask: (id: string, patch: Partial<Task>) => void;
  deleteTask: (id: string) => void;

  // subtasks/comments
  addSubtask: (taskId: string, text: string) => void;
  toggleSubtask: (taskId: string, subtaskId: string) => void;
  addComment: (taskId: string, text: string) => void;

  addEvent: (partial: Omit<CalendarEvent, "id">) => void;

  setCalendarFilters: (patch: Partial<Filters>) => void;

  searchAll: (query: string) => {
    meetings: Meeting[];
    tasks: Task[];
    messages: Message[];
  };

  toast: (text: string) => void;
  dismissToast: (id: string) => void;

  openDrawer: (view: DrawerView) => void;
  closeDrawer: () => void;

  pushSuggestion: (
    s: Omit<Suggestion, "id" | "createdAt" | "status">
  ) => void;
  applySuggestion: (id: string) => void;
  dismissSuggestion: (id: string) => void;

  runCoordinatorScan: () => void;

  startUploadJob: (file: File, title?: string) => Promise<void>;

  // command palette
  setCmdOpen: (open: boolean) => void;
  setCmdQuery: (q: string) => void;
  getCommandItems: () => CommandItem[];

  // dashboard helpers
  getStats: () => {
    total: number;
    done: number;
    blocked: number;
    overdue: number;
    dueSoon: number;
  };
  getDueSoonTasks: () => Task[];
  getOverdueTasks: () => Task[];
};

function nowISO() {
  return new Date().toISOString();
}

const LAST_SEEN_BOOT_ID_KEY = "workspace_last_seen_boot_id";

function toEpochMs(value?: string | null): number {
  if (!value) return 0;
  const ms = Date.parse(value);
  return Number.isNaN(ms) ? 0 : ms;
}

function envMyTaskName(): string {
  if (typeof import.meta !== "undefined") {
    const v = (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_MY_TASK_NAME;
    if (v && v.trim()) return v.trim();
  }
  return "Zhansulu";
}

export const useWorkspace = create<WorkspaceState>((set, get) => ({
  meId: "u_aya", // current user; backend seeds u_aya, u_zhansulu, u_aigerim
  myTaskName: envMyTaskName(),
  serverBootId: null,
  serverStartedAt: null,
  apiReady: false,
  apiLoading: false,
  apiError: null,
  wsConnected: false,
  lastWsMessageType: null,

  members: mock.members,
  chats: mock.chats,
  messages: mock.messages,
  meetings: mock.meetings,
  tasks: mock.tasks,
  events: mock.events,

  selectedChatId: "c_team",
  selectedMeetingId: "meet_1",

  calendarFilters: {
    showMyTasks: true,
    showTeamTasks: true,
    showMeetings: true,
    showEvents: true,
    deadlinesOnly: false,
  },

  toasts: [],

  drawer: { kind: "none" },
  suggestions: [],
  uploadJobs: [],

  cmdOpen: false,
  cmdQuery: "",

  syncServerMeta: (meta) => {
    const bootId = String(meta?.boot_id || "").trim();
    const startedAt = String(meta?.started_at || "").trim();
    if (!bootId) return;
    const prev = typeof localStorage !== "undefined" ? localStorage.getItem(LAST_SEEN_BOOT_ID_KEY) : null;
    const bootChanged = Boolean(prev && prev !== bootId);
    if (bootChanged) {
      get().clearForNewBoot();
    }
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(LAST_SEEN_BOOT_ID_KEY, bootId);
    }
    set({ serverBootId: bootId, serverStartedAt: startedAt || null });
  },

  clearForNewBoot: () =>
    set({
      messages: [],
      tasks: [],
      events: [],
      suggestions: [],
      uploadJobs: [],
      toasts: [],
      drawer: { kind: "none" },
      selectedChatId: "c_team",
      selectedMeetingId: "meet_1",
    }),

  setMyTaskName: (name) => set({ myTaskName: name.trim() || envMyTaskName() }),

  connectRealtime: () => {
    const g = globalThis as typeof globalThis & { __workspace_ws?: WebSocket | null };
    if (g.__workspace_ws && (g.__workspace_ws.readyState === WebSocket.OPEN || g.__workspace_ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    try {
      const ws = new WebSocket(api.wsUrl());
      g.__workspace_ws = ws;
      ws.onopen = () => {
        set({ wsConnected: true });
        api.getMeta().then((meta) => get().syncServerMeta(meta)).catch(() => undefined);
      };
      ws.onclose = () => set({ wsConnected: false });
      ws.onerror = () => set({ wsConnected: false });
      ws.onmessage = (ev) => {
        try {
          const payload = JSON.parse(String(ev.data || "{}"));
          // Temporary debug to trace WS contract issues in browser console.
          console.log("[ws]", payload?.type, payload);
          set({ lastWsMessageType: String(payload?.type || "unknown") });
          const data = payload && typeof payload === "object" && payload.data && typeof payload.data === "object" ? payload.data : payload;
          if (payload.type === "server_meta" && data) {
            const d = data as { boot_id?: string; started_at?: string };
            if (d.boot_id && d.started_at) {
              get().syncServerMeta({ boot_id: d.boot_id, started_at: d.started_at });
              void get().loadFromApi();
            }
          } else if (payload.type === "chat_message" && data) {
            const m = data as { id: number; sender: string; text: string; created_at: string };
            set((s) => {
              const id = String(m.id);
              if (s.messages.some((x) => x.id === id)) return s;
              return {
                messages: [
                  ...s.messages,
                  { id, chatId: s.selectedChatId || "c_team", senderId: m.sender || "User", text: m.text, createdAt: m.created_at },
                ],
              };
            });
          } else if (payload.type === "ai_suggestions") {
            const messageId = Number(data?.message_id || payload?.message_id || 0);
            const tasks = Array.isArray(data?.tasks) ? data.tasks : Array.isArray(payload?.tasks) ? payload.tasks : [];
            const events = Array.isArray(data?.events) ? data.events : Array.isArray(payload?.events) ? payload.events : [];
            for (const t of tasks) {
              get().pushSuggestion({
                type: "ADD_TASK",
                title: "AI task suggestion",
                detail: `${t.title}${t.assignee ? ` • ${t.assignee}` : ""}${t.due_at ? ` • ${t.due_at}` : ""}`,
                payload: { kind: "backend_task", messageId, task: t as BackendSuggestionTask },
              });
            }
            for (const e of events) {
              get().pushSuggestion({
                type: "SCHEDULE_EVENT",
                title: "AI event suggestion",
                detail: `${e.title}${e.start_at ? ` • ${e.start_at}` : ""}`,
                payload: { kind: "backend_event", messageId, event: e as BackendSuggestionEvent },
              });
            }
          } else if (
            payload.type === "tasks_confirmed" ||
            payload.type === "events_confirmed" ||
            payload.type === "meeting_ai_suggestions"
          ) {
            void get().loadFromApi();
          }
        } catch {
          // ignore malformed ws payload
        }
      };
    } catch {
      set({ wsConnected: false });
    }
  },

  disconnectRealtime: () => {
    const g = globalThis as typeof globalThis & { __workspace_ws?: WebSocket | null };
    if (g.__workspace_ws) {
      g.__workspace_ws.close();
      g.__workspace_ws = null;
    }
    set({ wsConnected: false });
  },

  toast: (text) => {
    const id = nanoid(8);
    set((s) => ({ toasts: [...s.toasts, { id, text }] }));
    setTimeout(() => get().dismissToast(id), 2500);
  },

  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),

  openDrawer: (view) => set({ drawer: view }),
  closeDrawer: () => set({ drawer: { kind: "none" } }),

  loadFromApi: async () => {
    set({ apiLoading: true, apiError: null });
    try {
      const [meta, taskRows, eventRows, chatRows, meetingRows] = await Promise.all([
        api.getMeta(),
        api.getTasks(),
        api.getEvents(),
        api.getChatMessages(),
        api.getMeetings(),
      ]);
      get().syncServerMeta(meta);
      const bootStartMs = toEpochMs(get().serverStartedAt || meta.started_at);
      const tasks = taskRows.filter((x) => x.type === "task").map(backendItemToTask);
      const filteredTasks = tasks.filter((t) => toEpochMs(t.createdAt) >= bootStartMs);
      const eventItems = eventRows
        .filter((x) => x.type === "event" && toEpochMs(x.created_at) >= bootStartMs)
        .map(backendItemToCalendarEvent)
        .filter(Boolean) as CalendarEvent[];
      const deadlineEvents = filteredTasks.map(taskToDeadlineEvent).filter(Boolean) as CalendarEvent[];
      const eventById: Record<string, CalendarEvent> = {};
      for (const ev of [...eventItems, ...deadlineEvents]) eventById[ev.id] = ev;
      const messages = (chatRows.messages || [])
        .filter((m) => toEpochMs(m.created_at) >= bootStartMs)
        .map((m) => ({
          id: String(m.id),
          chatId: "c_team",
          senderId: m.sender || "User",
          text: m.text,
          createdAt: m.created_at,
        }));

      const names = Array.from(
        new Set(
          filteredTasks
            .map((t) => t.assigneeName)
            .filter((v): v is string => Boolean(v && v !== "TEAM"))
        )
      );
      const dynamicMembers = names.map((name) => ({
        id: name,
        name,
        avatar: undefined,
      }));

      const meetings = (meetingRows.meetings || [])
        .filter((m) => toEpochMs(m.created_at) >= bootStartMs)
        .map(backendMeetingToMeeting)
        .sort((a, b) => (a.startAt < b.startAt ? 1 : -1));

      set({
        members: dynamicMembers.length ? dynamicMembers : mock.members,
        chats: mock.chats,
        messages,
        meetings,
        tasks: filteredTasks,
        events: Object.values(eventById).sort((a, b) => (a.startAt > b.startAt ? 1 : -1)),
        apiReady: true,
        apiLoading: false,
        apiError: null,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to load backend data";
      set({ apiReady: false, apiLoading: false, apiError: msg });
    }
  },

  pushSuggestion: (s) => {
    const suggestion: Suggestion = {
      id: nanoid(10),
      createdAt: nowISO(),
      status: "pending",
      ...s,
    };
    set((st) => ({ suggestions: [suggestion, ...st.suggestions] }));
  },

  applySuggestion: (id) => {
    const s = get().suggestions.find((x) => x.id === id);
    if (!s || s.status !== "pending") return;

    if (s.payload.kind === "task") {
      const newId = get().addTask({
        ...s.payload.task,
        source: "AI",
        status: "Not started",
        progress: 0,
      });
      get().toast("Applied: task added");
      // open drawer for immediate “wow”
      get().openDrawer({ kind: "task", id: newId });
    } else if (s.payload.kind === "backend_task") {
      api
        .confirmTasks({ message_id: s.payload.messageId, tasks: [s.payload.task] })
        .then(() => get().loadFromApi())
        .catch((er: Error) => get().toast(er?.message ?? "Failed to confirm task"));
      get().toast("Applied: task confirmed");
    } else if (s.payload.kind === "backend_event") {
      api
        .confirmEvents({ message_id: s.payload.messageId, events: [s.payload.event] })
        .then(() => get().loadFromApi())
        .catch((er: Error) => get().toast(er?.message ?? "Failed to confirm event"));
      get().toast("Applied: event confirmed");
    } else if (s.payload.kind === "deadline") {
      get().updateTask(s.payload.taskId, { dueDate: s.payload.dueDate });
      get().toast("Applied: deadline set");
    } else if (s.payload.kind === "event") {
      get().addEvent(s.payload.event);
      get().toast("Applied: event scheduled");
    } else if (s.payload.kind === "risk") {
      get().toast("Risk acknowledged");
    }

    set((st) => ({
      suggestions: st.suggestions.map((x) => (x.id === id ? { ...x, status: "applied" } : x)),
    }));
  },

  dismissSuggestion: (id) =>
    set((st) => ({
      suggestions: st.suggestions.map((x) => (x.id === id ? { ...x, status: "dismissed" } : x)),
    })),

  selectChat: (id) => set({ selectedChatId: id }),

  sendMessage: (text) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    const sender = get().myTaskName.trim() || "User";
    api
      .sendChat({ sender, text: trimmed })
      .then((res) => {
        const m = res?.message;
        if (!m) return;
        set((s) => {
          const id = String(m.id);
          if (s.messages.some((x) => x.id === id)) return s;
          return {
            messages: [
              ...s.messages,
              {
                id,
                chatId: s.selectedChatId || "c_team",
                senderId: m.sender || sender,
                text: m.text,
                createdAt: m.created_at,
              },
            ],
          };
        });
      })
      .catch(() => {
        const chatId = get().selectedChatId;
        const msg: Message = {
          id: nanoid(),
          chatId,
          senderId: sender,
          text: trimmed,
          createdAt: nowISO(),
        };
        set((s) => ({ messages: [...s.messages, msg] }));
      });
  },

  selectMeeting: (id) => set({ selectedMeetingId: id }),

  extractMeetingTasksToDraft: () => {
    const m = get().meetings.find((x) => x.id === get().selectedMeetingId);
    if (!m) return [];
    return m.extractedTasks.map((t) => ({
      id: nanoid(),
      title: t.title,
      description: t.description,
      assigneeId: t.assigneeId,
      dueDate: t.dueDate,
      status: "Not started",
      progress: 0,
      source: t.source,
      meetingId: m.id,
      createdAt: nowISO(),
      subtasks: [],
      comments: [],
    }));
  },

  addMeetingTasksToTracker: () => {
    const drafts = get().extractMeetingTasksToDraft();
    if (!drafts.length) return;
    set((s) => ({ tasks: [...drafts, ...s.tasks] }));

    const m = get().meetings.find((x) => x.id === get().selectedMeetingId);
    if (m) {
      const exists = get().events.some((e) => e.meetingId === m.id);
      if (!exists) {
        const start = new Date(m.startAt);
        const end = addMinutes(start, m.durationMin);
        get().addEvent({
          type: "meeting",
          title: m.title,
          startAt: start.toISOString(),
          endAt: end.toISOString(),
          ownerId: "TEAM",
          meetingId: m.id,
        });
      }
    }

    get().toast("Meeting tasks added");
    get().runCoordinatorScan();
  },

  addTask: (partial) => {
    const id = nanoid();
    const task: Task = {
      id,
      title: partial.title,
      description: partial.description ?? "",
      assigneeId: partial.assigneeId ?? "TEAM",
      assigneeName: partial.assigneeName ?? (partial.assigneeId === "TEAM" ? "TEAM" : undefined),
      dueDate: partial.dueDate,
      status: (partial.status as TaskStatus) ?? "Not started",
      progress: partial.progress ?? 0,
      source: partial.source ?? "Manual",
      meetingId: partial.meetingId,
      chatId: partial.chatId,
      createdAt: nowISO(),
      subtasks: partial.subtasks ?? [],
      comments: partial.comments ?? [],
    };

    set((s) => ({ tasks: [task, ...s.tasks] }));

    if (task.dueDate) {
      const start = new Date(task.dueDate + "T09:00:00");
      get().addEvent({
        type: "task",
        title: `Deadline: ${task.title}`,
        startAt: start.toISOString(),
        ownerId: task.assigneeId === "TEAM" ? "TEAM" : task.assigneeId,
        assigneeName: task.assigneeName,
        taskId: task.id,
      });
    }

    return id;
  },

  updateTask: (id, patch) => {
    set((s) => ({
      tasks: s.tasks.map((t) => (t.id === id ? { ...t, ...patch } : t)),
    }));
    get().runCoordinatorScan();
  },

  deleteTask: (id) => {
    set((s) => ({
      tasks: s.tasks.filter((t) => t.id !== id),
      events: s.events.filter((e) => e.taskId !== id),
    }));
    get().toast("Task deleted");
    get().runCoordinatorScan();
  },

  addSubtask: (taskId, text) => {
    const sub: Subtask = { id: nanoid(8), text: text.trim(), done: false };
    set((s) => ({
      tasks: s.tasks.map((t) =>
        t.id === taskId ? { ...t, subtasks: [sub, ...t.subtasks] } : t
      ),
    }));
  },

  toggleSubtask: (taskId, subtaskId) => {
    set((s) => ({
      tasks: s.tasks.map((t) =>
        t.id === taskId
          ? {
              ...t,
              subtasks: t.subtasks.map((st) =>
                st.id === subtaskId ? { ...st, done: !st.done } : st
              ),
            }
          : t
      ),
    }));
  },

  addComment: (taskId, text) => {
    const c: TaskComment = {
      id: nanoid(8),
      authorId: get().meId,
      text: text.trim(),
      createdAt: nowISO(),
    };
    set((s) => ({
      tasks: s.tasks.map((t) =>
        t.id === taskId ? { ...t, comments: [...t.comments, c] } : t
      ),
    }));
  },

  addEvent: (partial) => {
    const event: CalendarEvent = { id: nanoid(), ...partial };
    set((s) => ({ events: [event, ...s.events] }));
  },

  setCalendarFilters: (patch) =>
    set((s) => ({ calendarFilters: { ...s.calendarFilters, ...patch } })),

  searchAll: (query) => {
    const q = query.trim().toLowerCase();
    if (!q) return { meetings: [], tasks: [], messages: [] };

    const meetings = get().meetings.filter(
      (m) =>
        m.title.toLowerCase().includes(q) ||
        m.summary.toLowerCase().includes(q) ||
        m.notes.toLowerCase().includes(q)
    );
    const tasks = get().tasks.filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        (t.description ?? "").toLowerCase().includes(q)
    );
    const messages = get().messages.filter((m) => m.text.toLowerCase().includes(q));

    return { meetings, tasks, messages };
  },

  runCoordinatorScan: () => {
    const meId = get().meId;
    const tasks = get().tasks;

    for (const t of tasks) {
      // Suggest deadline if missing for my tasks
      if (!t.dueDate && t.assigneeId === meId && t.status !== "Done") {
        const has = get().suggestions.some(
          (s) =>
            s.type === "SET_DEADLINE" &&
            s.payload.kind === "deadline" &&
            s.payload.taskId === t.id &&
            s.status === "pending"
        );
        if (!has) {
          const tomorrow = new Date();
          tomorrow.setDate(tomorrow.getDate() + 1);
          const suggestionDate = formatISO(tomorrow, { representation: "date" });
          get().pushSuggestion({
            type: "SET_DEADLINE",
            title: "Missing deadline",
            detail: `Task “${t.title}” has no due date. Suggest ${suggestionDate}.`,
            payload: { kind: "deadline", taskId: t.id, dueDate: suggestionDate },
          });
        }
      }

      if (!t.dueDate) continue;

      const due = new Date(t.dueDate + "T23:59:59");
      const now = new Date();

      const overdue = due.getTime() < now.getTime() && t.status !== "Done";
      const dueInHours = differenceInHours(due, now);
      const dueInDays = differenceInDays(due, now);

      const risky =
        (dueInHours <= 24 && t.progress < 30 && t.status !== "Done") ||
        (dueInDays <= 1 && t.status === "Not started");

      const already = get().suggestions.some(
        (s) =>
          s.payload.kind === "risk" &&
          s.payload.taskId === t.id &&
          s.status === "pending"
      );

      if ((overdue || risky) && !already) {
        get().pushSuggestion({
          type: "RISK_ALERT",
          title: overdue ? "Overdue task" : "Task at risk",
          detail: overdue
            ? `“${t.title}” is overdue. Update status or change deadline.`
            : `“${t.title}” is due soon with low progress.`,
          payload: { kind: "risk", taskId: t.id },
        });
      }
    }
  },

  startUploadJob: async (file, title) => {
    const jobId = nanoid(10);
    const filename = file.name || "meeting-upload";
    const job: UploadJob = {
      id: jobId,
      filename,
      status: "uploading",
      progress: 5,
      createdAt: nowISO(),
    };
    set((s) => ({ uploadJobs: [job, ...s.uploadJobs] }));
    get().toast("Upload started");

    const setJob = (status: UploadJob["status"], progress: number, meetingIdCreated?: string) => {
      set((s) => ({
        uploadJobs: s.uploadJobs.map((j) =>
          j.id === jobId ? { ...j, status, progress, meetingIdCreated: meetingIdCreated ?? j.meetingIdCreated } : j
        ),
      }));
    };

    try {
      setJob("transcribing", 25);
      const res = await api.uploadMeeting(file, { title, autoConfirm: true });
      setJob("summarizing", 60);
      setJob("extracting", 85);
      await get().loadFromApi();
      const newMeetingId = String(res?.meeting?.id ?? "");
      if (newMeetingId) set({ selectedMeetingId: newMeetingId });
      setJob("done", 100, newMeetingId || undefined);
      get().toast("Upload processed: transcript, tasks and calendar updated");
      get().runCoordinatorScan();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Upload failed";
      set((s) => ({
        uploadJobs: s.uploadJobs.map((j) => (j.id === jobId ? { ...j, status: "idle", progress: 0 } : j)),
      }));
      get().toast(message);
    }
  },

  setCmdOpen: (open) => set({ cmdOpen: open, cmdQuery: open ? "" : get().cmdQuery }),
  setCmdQuery: (q) => set({ cmdQuery: q }),

  getCommandItems: () => {
    const q = get().cmdQuery.trim().toLowerCase();
    const base: CommandItem[] = [
      { id: "nav_dash", kind: "nav", label: "Go to Dashboard", href: "/dashboard" },
      { id: "nav_meet", kind: "nav", label: "Go to Meetings", href: "/meetings" },
      { id: "nav_tasks", kind: "nav", label: "Go to Tasks", href: "/tasks" },
      { id: "nav_cal", kind: "nav", label: "Go to Calendar", href: "/calendar" },
      { id: "nav_chat", kind: "nav", label: "Go to Chat", href: "/chat" },
    ];

    const tasks = get().tasks.slice(0, 20).map((t) => ({
      id: "t_" + t.id,
      kind: "task" as const,
      label: t.title,
      hint: `Task • ${t.status}${t.dueDate ? ` • due ${t.dueDate}` : ""}`,
      entityId: t.id,
    }));

    const meetings = get().meetings.slice(0, 20).map((m) => ({
      id: "m_" + m.id,
      kind: "meeting" as const,
      label: m.title,
      hint: `Meeting • ${new Date(m.startAt).toLocaleDateString()}`,
      entityId: m.id,
    }));

    const all = [...base, ...tasks, ...meetings];
    if (!q) return all;

    return all.filter(
      (i) =>
        i.label.toLowerCase().includes(q) ||
        (i.hint ?? "").toLowerCase().includes(q)
    );
  },

  getStats: () => {
    const tasks = get().tasks;
    const now = new Date();
    let done = 0, blocked = 0, overdue = 0, dueSoon = 0;

    for (const t of tasks) {
      if (t.status === "Done") done++;
      if (t.status === "Blocked") blocked++;
      if (t.dueDate && t.status !== "Done") {
        const due = new Date(t.dueDate + "T23:59:59");
        if (due < now) overdue++;
        else if (differenceInHours(due, now) <= 48) dueSoon++;
      }
    }

    return { total: tasks.length, done, blocked, overdue, dueSoon };
  },

  getDueSoonTasks: () => {
    const tasks = get().tasks;
    const now = new Date();
    return tasks
      .filter((t) => t.dueDate && t.status !== "Done")
      .filter((t) => {
        const due = new Date(t.dueDate! + "T23:59:59");
        return due >= now && differenceInHours(due, now) <= 48;
      })
      .slice(0, 6);
  },

  getOverdueTasks: () => {
    const tasks = get().tasks;
    const now = new Date();
    return tasks
      .filter((t) => t.dueDate && t.status !== "Done")
      .filter((t) => new Date(t.dueDate! + "T23:59:59") < now)
      .slice(0, 6);
  },
}));
