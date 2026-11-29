#!/usr/bin/env bash
# Start Sohogi on macOS / Linux (the .bat files do the same on Windows).
set -e
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
set -a; . ./.env; set +a
if command -v ollama >/dev/null 2>&1; then
  curl -s http://127.0.0.1:11434/api/tags >/dev/null 2>&1 || (ollama serve >/dev/null 2>&1 & sleep 4)
else
  echo "Note: Ollama is not installed. Everything works except 'Ask Space' answers."
fi
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -c "import fastapi, uvicorn, bs4, skyfield" 2>/dev/null || .venv/bin/pip install -r requirements.txt
echo "Sohogi is starting at http://127.0.0.1:8000"
exec .venv/bin/python -m uvicorn app.main:app --reload
