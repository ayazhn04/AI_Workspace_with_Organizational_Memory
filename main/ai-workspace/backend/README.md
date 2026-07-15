# Team Workspace API (Backend)

FastAPI + SQLite backend for the task + calendar app. Compatible with the existing frontend.

## How to run locally

1. **Create a virtualenv and install dependencies** (from repo root or from `backend/`):

   ```bash
   cd ai-workspace/backend
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Start the server**:

   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

   API base: `http://localhost:8000`

3. **Optional**: Create a `.env` in `backend/`:

   ```
   DATABASE_URL=sqlite:///./workspace.db
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=mistral
   CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
   ```

## Curl examples (10+)

```bash
BASE="http://localhost:8000"

# 1. Health
curl -s $BASE/health

# 2. List users (seeded: Aya, Zhansulu, Aigerim)
curl -s $BASE/users

# 3. Create user
curl -s -X POST $BASE/users -H "Content-Type: application/json" -d '{"name":"Test User","email":"test@example.com"}'

# 4. List tasks
curl -s $BASE/tasks

# 5. Create task (with due date → creates calendar event)
curl -s -X POST $BASE/tasks -H "Content-Type: application/json" -d '{"title":"New task","dueDate":"2026-03-01","assigneeId":"u_aya"}'

# 6. Get single task (replace TASK_ID with id from step 5)
curl -s $BASE/tasks/TASK_ID

# 7. Update task
curl -s -X PATCH $BASE/tasks/TASK_ID -H "Content-Type: application/json" -d '{"status":"In progress","progress":50}'

# 8. List events (optional range)
curl -s "$BASE/events?from=2026-02-01&to=2026-02-28"
curl -s $BASE/events

# 9. Create event
curl -s -X POST $BASE/events -H "Content-Type: application/json" -d '{"type":"event","title":"Team sync","startAt":"2026-02-25T10:00:00Z","endAt":"2026-02-25T10:30:00Z"}'

# 10. Delete task (removes linked calendar event)
curl -s -X DELETE $BASE/tasks/TASK_ID

# 11. Ingest text via Ollama (requires Ollama at localhost:11434, e.g. mistral)
curl -s -X POST $BASE/ingest/text -H "Content-Type: application/json" -d '{"text":"Call John on Friday at 9am. Send proposal by Thursday. Lab report due Friday.","source":"notes"}'
```

## Tests

```bash
# From backend/ with venv activated
pip install pytest httpx
pytest tests/ -v
```

## Assumptions

- SQLite for local dev; switch `DATABASE_URL` to Postgres for production.
- Ollama is optional; `/ingest/text` returns 422 if Ollama is unavailable or returns invalid JSON.
- Default users (Aya, Zhansulu, Aigerim) are seeded on first run.
- Task `assigneeId` is a single user id or `"TEAM"`; unassigned is stored as null and returned as `"TEAM"` for frontend compatibility.
