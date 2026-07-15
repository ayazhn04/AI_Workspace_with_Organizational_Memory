# How to run locally

## Backend (one command)

```bash
cd ai-workspace/backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API: **http://localhost:8000**  
Docs: http://localhost:8000/docs

## Frontend (one command)

```bash
cd ai-workspace
npm install
npm run dev
```

App: **http://localhost:5173**

### Use backend from frontend

Create `ai-workspace/.env` (or set before `npm run dev`):

```
VITE_API_BASE_URL=http://localhost:8000
```

Restart the dev server after changing `.env`. Without this, the app uses mock data.

## Optional: Ollama for /ingest/text

1. Install [Ollama](https://ollama.ai) and run: `ollama pull mistral`
2. Keep Ollama running (default: http://localhost:11434)
3. Backend env: `OLLAMA_MODEL=mistral` (default)

Then `POST /ingest/text` with `{"text": "..."}` will extract tasks and events and persist them.

## Tests

**Backend (from `ai-workspace/backend` with venv active):**

```bash
pip install pytest httpx
pytest tests/ -v
```

**Frontend:** `npm run build` and fix any TypeScript errors.
