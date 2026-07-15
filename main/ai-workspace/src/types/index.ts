export type ID = string;

export type Member = {
  id: ID;
  name: string;
  avatar?: string;
};

export type TaskStatus = "Not started" | "In progress" | "Done" | "Blocked";
export type TaskSource = "AI" | "Manual";

export type TaskComment = {
  id: ID;
  authorId: ID | "AI";
  text: string;
  createdAt: string;
};

export type Subtask = {
  id: ID;
  text: string;
  done: boolean;
};

export type Task = {
  id: ID;
  title: string;
  description?: string;
  assigneeId: ID | "TEAM";
  assigneeName?: string;
  dueDate?: string; // "YYYY-MM-DD"
  dueAt?: string; // "YYYY-MM-DDTHH:MM:SS" local
  status: TaskStatus;
  progress: number; // 0..100
  source: TaskSource;
  meetingId?: ID;
  chatId?: ID;
  createdAt: string;

  subtasks: Subtask[];
  comments: TaskComment[];
};

export type Meeting = {
  id: ID;
  title: string;
  startAt: string; // ISO datetime
  durationMin: number;
  participantIds: ID[];
  summary: string;
  decisions: string[];
  notes: string; // “full notes”
  extractedTasks: Omit<Task, "id" | "createdAt" | "status" | "progress" | "subtasks" | "comments">[];
};

export type ChatType = "group" | "dm";

export type Chat = {
  id: ID;
  name: string;
  type: ChatType;
  memberIds: ID[];
};

export type Message = {
  id: ID;
  chatId: ID;
  senderId: ID | "AI_MOD";
  text: string;
  createdAt: string;
};

export type CalendarItemType = "meeting" | "task" | "event";

export type CalendarEvent = {
  id: ID;
  type: CalendarItemType;
  title: string;
  startAt: string; // ISO datetime
  endAt?: string; // ISO datetime
  ownerId?: ID | "TEAM";
  assigneeName?: string;
  taskId?: ID;
  meetingId?: ID;
};
