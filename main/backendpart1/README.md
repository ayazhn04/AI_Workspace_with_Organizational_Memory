# Backend MVP Flow

## Run

```bash
cd /Users/zhansuluabidolla/Downloads/shecodes/backendpart1
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

## Realtime endpoints

- `GET /chat/messages`
- `POST /chat/send`
- `POST /tasks/confirm`
- `POST /events/confirm`
- `GET /tasks`
- `GET /events`
- `WS /ws`

## Demo

1) Send boss message:

```bash
curl -X POST http://localhost:8000/chat/send \
  -H "Content-Type: application/json" \
  -d '{"sender":"Boss","text":"@Zhansulu finish lab report by Friday. @Aya prepare slides by Thursday. Team submit repo by Monday."}'
```

2) Confirm extracted tasks:

```bash
curl -X POST http://localhost:8000/tasks/confirm \
  -H "Content-Type: application/json" \
  -d '{"message_id":1,"tasks":[]}'
```

3) Confirm extracted events:

```bash
curl -X POST http://localhost:8000/events/confirm \
  -H "Content-Type: application/json" \
  -d '{"message_id":1,"events":[]}'
```

4) Inspect persisted data:

```bash
curl http://localhost:8000/tasks
curl http://localhost:8000/events
curl http://localhost:8000/chat/messages
```
