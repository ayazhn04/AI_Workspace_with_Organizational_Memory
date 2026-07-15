#!/bin/bash
# Quick test with curl only. No Python deps.
# Usage: ./test_curl.sh
# Prerequisites: server running (uvicorn app:app --reload)

BASE="${BASE:-http://127.0.0.1:8000}"

echo "Testing AI Workflow Backend at $BASE"
echo "----------------------------------------"

echo ""
echo "1. GET /items"
curl -s -w "\nHTTP %{http_code}\n" "$BASE/items" | head -80

echo ""
echo "2. POST /ingest (sample text)"
curl -s -w "\nHTTP %{http_code}\n" -X POST "$BASE/ingest" \
  -H "Content-Type: application/json" \
  -d '{"text":"Team sync on Monday at 10:00. Submit report by Tuesday. Design review Wednesday 14:00.","model":"mistral"}'

echo ""
echo "----------------------------------------"
echo "Done. Check HTTP 200 and JSON body above."
