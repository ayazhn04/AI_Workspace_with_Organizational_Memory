# Meeting Summary AI Backend

TypeScript Express backend for AI-powered meeting summarization using OpenAI Whisper and GPT-4o-mini.

## Setup

```bash
npm install
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

## Development

```bash
npm run dev
```

Runs the server with `tsx watch` for hot reload.

## Production

```bash
npm run build
npm start
```

## API

### POST /api/meetings/upload

Upload an audio/video file for transcription and summarization.

- **Content-Type:** `multipart/form-data`
- **Field:** `file` (mp4, m4a, mp3, wav, webm)
- **Optional fields:** `team_id`, `created_by`

**Response (201):**
```json
{
  "meeting_id": "uuid",
  "status": "processing"
}
```

### GET /api/meetings/:meeting_id

Get meeting status and results.

**Response (processing):**
```json
{
  "meeting_id": "uuid",
  "status": "transcribing"
}
```

**Response (done):**
```json
{
  "meeting_id": "uuid",
  "status": "done",
  "transcript_text": "...",
  "ai_output": {
    "title": "...",
    "keyPoints": [],
    "actionItems": [],
    "decisions": [],
    "nextSteps": []
  }
}
```

**Response (failed):**
```json
{
  "meeting_id": "uuid",
  "status": "failed",
  "error_message": "..."
}
```

## Project Structure

```
├── src/
│   ├── config/       # Config from env
│   ├── db/           # SQLite + meetings CRUD
│   ├── routes/       # Express routes
│   ├── services/     # Whisper + GPT processor
│   ├── types/        # TypeScript types
│   └── index.ts      # Entry point
├── uploads/          # Uploaded files
├── data/             # SQLite (dev.db)
├── package.json
└── tsconfig.json
```
