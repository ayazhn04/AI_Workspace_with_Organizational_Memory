import type { CalendarEvent, Meeting, Task } from "../types";

const QYZYLORDA_TZ_OFFSET = "+05:00";

const getEnv = (key: string): string | undefined =>
  typeof import.meta !== "undefined" ? (import.meta as ImportMeta & { env?: Record<string, string> }).env?.[key] : undefined;

const getBase = () =>
  getEnv("VITE_API_URL") ||
  getEnv("NEXT_PUBLIC_API_URL") ||
  getEnv("VITE_API_BASE_URL") ||
  "http://localhost:8000";

export type BackendItem = {
  id: number;
  message_id: number;
  type: "task" | "event";
  title: string;
  due_date: string | null;
  due_at?: string | null;
  start: string | null;
  end: string | null;
  timezone: string | null;
  priority: "low" | "medium" | "high" | "critical" | string | null;
  confidence: number;
  assignee_name?: string | null;
  created_at: string;
};

export type BackendChatMessage = {
  id: number;
  sender: string;
  text: string;
  created_at: string;
};

export type BackendMeta = {
  boot_id: string;
  started_at: string;
};

export type BackendSuggestionTask = {
  title: string;
  assignee: string;
  priority: string;
  confidence: number;
  evidence?: string;
  due_at?: string | null;
  message_id: number;
};

export type BackendSuggestionEvent = {
  title: string;
  start_at: string;
  end_at: string;
  attendees: string[];
  confidence: number;
  message_id: number;
};

export type BackendMeetingTask = {
  title: string;
  assignee?: string | null;
  due_at?: string | null;
  priority?: string | null;
  confidence?: number;
  evidence?: string;
  meeting_id?: number;
  message_id?: number | null;
};

export type BackendMeetingEvent = {
  title: string;
  start_at?: string | null;
  end_at?: string | null;
  attendees?: string[];
  confidence?: number;
  evidence?: string;
  meeting_id?: number;
  message_id?: number | null;
};

export type BackendMeeting = {
  id: number;
  message_id?: number | null;
  title: string;
  transcript_text?: string;
  summary?: string;
  decisions?: string[];
  tasks?: BackendMeetingTask[];
  events?: BackendMeetingEvent[];
  status?: string;
  error_message?: string | null;
  created_at?: string;
  updated_at?: string;
};

function withTimezoneIfMissing(value: string): string {
  if (!value) return value;
  if (/([zZ]|[+-]\d{2}:\d{2})$/.test(value)) return value;
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return `${value}T09:00:00${QYZYLORDA_TZ_OFFSET}`;
  return `${value}${QYZYLORDA_TZ_OFFSET}`;
}

function normAssigneeName(name?: string | null): string | undefined {
  const trimmed = (name ?? "").trim();
  return trimmed ? trimmed : undefined;
}

function toTaskStatus(priority?: string | null): Task["status"] {
  if (priority === "critical") return "Blocked";
  if (priority === "high") return "In progress";
  return "Not started";
}

function toTaskProgress(priority?: string | null): number {
  if (priority === "critical") return 10;
  if (priority === "high") return 30;
  if (priority === "low") return 70;
  return 0;
}

export function backendItemToTask(item: BackendItem): Task {
  const assigneeName = normAssigneeName(item.assignee_name);
  const dueAt = (item.due_at ?? "").trim() || undefined;
  const dueDate = dueAt ? dueAt.slice(0, 10) : item.due_date ?? undefined;
  return {
    id: String(item.id),
    title: item.title,
    description: "",
    assigneeId: assigneeName ?? "TEAM",
    assigneeName: assigneeName ?? "TEAM",
    dueDate,
    dueAt,
    status: toTaskStatus(item.priority),
    progress: toTaskProgress(item.priority),
    source: "AI",
    createdAt: item.created_at,
    subtasks: [],
    comments: [],
  };
}

export function backendItemToCalendarEvent(item: BackendItem): CalendarEvent | null {
  if (!item.start) return null;
  const startAt = withTimezoneIfMissing(item.start);
  const endAt = item.end ? withTimezoneIfMissing(item.end) : undefined;
  return {
    id: `evt_${item.id}`,
    type: "event",
    title: item.title,
    startAt,
    endAt,
    assigneeName: normAssigneeName(item.assignee_name),
  };
}

export function taskToDeadlineEvent(task: Task): CalendarEvent | null {
  if (!task.dueAt && !task.dueDate) return null;
  const startAt = task.dueAt
    ? withTimezoneIfMissing(task.dueAt)
    : `${task.dueDate}T23:59:00${QYZYLORDA_TZ_OFFSET}`;
  return {
    id: `task_deadline_${task.id}`,
    type: "task",
    title: `Deadline: ${task.title}`,
    startAt,
    assigneeName: task.assigneeName,
    taskId: task.id,
  };
}

function pickMeetingStartAt(m: BackendMeeting): string {
  const startFromEvent = (m.events || []).find((e) => e.start_at)?.start_at;
  if (startFromEvent && String(startFromEvent).trim()) return String(startFromEvent);
  const created = (m.created_at || "").trim();
  if (created) return created;
  return new Date().toISOString();
}

function estimateMeetingDurationMin(m: BackendMeeting): number {
  const firstEvent = (m.events || []).find((e) => e.start_at && e.end_at);
  if (!firstEvent?.start_at || !firstEvent?.end_at) return 60;
  const start = Date.parse(firstEvent.start_at);
  const end = Date.parse(firstEvent.end_at);
  if (Number.isNaN(start) || Number.isNaN(end) || end <= start) return 60;
  return Math.max(15, Math.round((end - start) / 60000));
}

export function backendMeetingToMeeting(m: BackendMeeting): Meeting {
  const extractedTasks = (m.tasks || []).map((t) => ({
    title: t.title,
    description: t.evidence || "",
    assigneeId: (t.assignee || "TEAM") as string,
    assigneeName: (t.assignee || "TEAM") as string,
    dueDate: (t.due_at || "").slice(0, 10) || undefined,
    dueAt: t.due_at || undefined,
    source: "AI" as const,
    meetingId: String(m.id),
  }));

  return {
    id: String(m.id),
    title: m.title || `Meeting ${m.id}`,
    startAt: pickMeetingStartAt(m),
    durationMin: estimateMeetingDurationMin(m),
    participantIds: [],
    summary: m.summary || "",
    decisions: Array.isArray(m.decisions) ? m.decisions : [],
    notes: m.transcript_text || "",
    extractedTasks,
  };
}

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const base = getBase();
  const url = path.startsWith("http") ? path : `${base.replace(/\/$/, "")}${path.startsWith("/") ? path : `/${path}`}`;
  const res = await fetch(url, {
    ...opts,
    headers: { "Content-Type": "application/json", ...opts?.headers },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

async function requestForm<T>(path: string, body: FormData): Promise<T> {
  const base = getBase();
  const url = path.startsWith("http") ? path : `${base.replace(/\/$/, "")}${path.startsWith("/") ? path : `/${path}`}`;
  const res = await fetch(url, { method: "POST", body });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  wsUrl: () => {
    const base = getBase();
    const u = new URL(base);
    u.protocol = u.protocol === "https:" ? "wss:" : "ws:";
    u.pathname = "/ws";
    return u.toString();
  },

  getChatMessages: () => request<{ messages: BackendChatMessage[] }>("/chat/messages"),
  getMeta: () => request<BackendMeta>("/meta"),
  sendChat: (body: { sender: string; text: string }) =>
    request<{
      ok: boolean;
      message: BackendChatMessage;
      suggestions: { tasks: BackendSuggestionTask[]; events: BackendSuggestionEvent[] };
      error?: string | null;
    }>("/chat/send", { method: "POST", body: JSON.stringify(body) }),
  confirmTasks: (body: { message_id: number; tasks: BackendSuggestionTask[] }) =>
    request<{ ok: boolean; tasks: unknown[] }>("/tasks/confirm", { method: "POST", body: JSON.stringify(body) }),
  confirmEvents: (body: { message_id: number; events: BackendSuggestionEvent[] }) =>
    request<{ ok: boolean; events: unknown[] }>("/events/confirm", { method: "POST", body: JSON.stringify(body) }),

  getTasks: () => request<BackendItem[]>("/tasks"),
  getEvents: () => request<BackendItem[]>("/events"),
  getMeetings: () => request<{ meetings: BackendMeeting[] }>("/meetings"),
  uploadMeeting: (file: File, opts?: { title?: string; autoConfirm?: boolean; model?: string }) => {
    const form = new FormData();
    form.append("file", file);
    if (opts?.title) form.append("title", opts.title);
    form.append("auto_confirm", String(opts?.autoConfirm ?? true));
    if (opts?.model) form.append("model", opts.model);
    return requestForm<{
      ok: boolean;
      meeting: BackendMeeting;
      data: {
        meeting_id: number;
        summary: string;
        decisions: string[];
        tasks: BackendMeetingTask[];
        events: BackendMeetingEvent[];
        error?: string | null;
      };
    }>("/meetings/upload", form);
  },
  ingestText: (body: { text: string; model?: string }) =>
    request<{ ok: boolean; message_id?: number; items: BackendItem[]; error?: string; raw_model_output?: string }>(
      "/ingest",
      { method: "POST", body: JSON.stringify(body) }
    ),
};
