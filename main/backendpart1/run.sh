#!/bin/bash
# Run the server using the project venv (no need to activate or have uvicorn in PATH)
# To use another port: PORT=8001 ./run.sh
cd "$(dirname "$0")"
PORT="${PORT:-8000}"
.venv/bin/python -m uvicorn app:app --reload --host 127.0.0.1 --port "$PORT"
