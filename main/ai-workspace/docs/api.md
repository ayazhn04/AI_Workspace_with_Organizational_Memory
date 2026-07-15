# API Contract (Frontend ↔ Backend)

This document describes the API expected by the existing frontend and implemented by the backend.

## Base URL

- Development: `http://localhost:8000` (configurable via `VITE_API_BASE_URL` in frontend).
- All responses are JSON. Datetimes are ISO 8601 strings (UTC).

---

## Endpoints

### Health

- **GET /health**  
  - Response: `{ "status": "ok" }`

### Users (team members)

- **GET /users**  
  - Response: `{ "users": [ { "id": string, "name": string, "email": string | null } ] }`  
  - Frontend type: `Member` has `id`, `name`, `avatar?`. Backend returns `id`, `name`, `email` (avatar optional later).

- **POST /users**  
  - Body: `{ "name": string, "email"?: string }`  
  - Response: `{ "id": string, "name": string, "email": string | null }`

### Tasks

- **GET /tasks**  
  - Response: `{ "tasks": Task[] }`  
  - Each task matches frontend `Task` shape below.

- **POST /tasks**  
  - Body: `TaskCreate` (title required; assigneeId optional, defaults to unassigned or first user).  
  - Response: `Task` (full task object).

- **PATCH /tasks/{id}**  
  - Body: partial `TaskUpdate` (any subset of fields).  
  - Response: `Task`.

- **DELETE /tasks/{id}**  
  - Response: `204 No Content` or `{ "ok": true }`.

#### Task JSON shape (matches frontend)

```json
{
  "id": "string",
  "title": "string",
  "description": "string (optional, can be empty)",
  "assigneeId": "string | \"TEAM\"",
  "dueDate": "YYYY-MM-DD | null",
  "status": "Not started" | "In progress" | "Blocked" | "Done",
  "progress": 0,
  "source": "AI" | "Manual",
  "meetingId": "string | null",
  "chatId": "string | null",
  "createdAt": "ISO datetime",
  "subtasks": [ { "id": "string", "text": "string", "done": false } ],
  "comments": [ { "id": "string", "authorId": "string | \"AI\"", "text": "string", "createdAt": "ISO datetime" } ]
}
```

- `assigneeId`: user id or `"TEAM"` for team-wide. Backend supports unassigned (empty/null) → frontend can show as "Unassigned" or treat as TEAM.
- `dueDate`: date only `YYYY-MM-DD` for frontend display and calendar.
- `progress`: 0–100 integer.

### Events (calendar)

- **GET /events**  
  - Query (optional): `?from=ISO date&to=ISO date` for range.  
  - Response: `{ "events": CalendarEvent[] }`.

- **POST /events**  
  - Body: `EventCreate`.  
  - Response: `CalendarEvent`.

- **PATCH /events/{id}**  
  - Body: partial `EventUpdate`.  
  - Response: `CalendarEvent`.

- **DELETE /events/{id}**  
  - Response: `204 No Content` or `{ "ok": true }`.

#### CalendarEvent JSON shape (matches frontend)

```json
{
  "id": "string",
  "type": "meeting" | "task" | "event",
  "title": "string",
  "startAt": "ISO datetime",
  "endAt": "ISO datetime | null",
  "ownerId": "string | \"TEAM\" | null",
  "taskId": "string | null",
  "meetingId": "string | null"
}
```

- Calendar shows events in **month** view; events are keyed by `startAt` (and optional `endAt`).  
- Tasks with `dueDate` should have a corresponding event with `type: "task"` and `taskId` set (backend creates/updates when task is created/updated).

### Ingest text (Ollama AI)

- **POST /ingest/text**  
  - Body: `{ "text": string, "source"?: "chat" | "meeting_report" | "notes" }`  
  - Backend: calls Ollama to extract tasks and events, then persists them.  
  - Response: `{ "tasks": Task[], "events": CalendarEvent[], "raw_model_output"?: object }`  
  - Created task/event objects as returned by API (same shape as GET /tasks and GET /events).

---

## CORS

- Backend must allow the frontend origin (e.g. `http://localhost:5173`).  
- Methods: GET, POST, PATCH, DELETE, OPTIONS.  
- Headers: Content-Type, Authorization (if added later).

---

## Frontend usage

- **Tasks list**: GET /tasks → render in Task Tracker; create/update/delete via POST/PATCH/DELETE.  
- **Calendar**: GET /events (optionally with `from`/`to` for current month) → display in month grid; task deadlines come from events with `type: "task"` and `taskId`.  
- **Members**: GET /users → assignee dropdowns; assigneeId in tasks is user id or `"TEAM"`.  
- **Ingest**: POST /ingest/text for chat/meeting/notes text → show created tasks/events and optionally add to state.

---

## Datetime rules

- Store in UTC; return ISO 8601 strings.  
- `dueDate` for tasks: date only `YYYY-MM-DD`.  
- Calendar event `startAt`/`endAt`: full ISO datetime (e.g. `2026-02-23T09:00:00Z`).  
- Frontend converts to local for display; backend uses UTC for range queries.
