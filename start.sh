#!/bin/sh
# Start the local Ollama server, then Sohogi on $PORT.
ollama serve >/tmp/ollama.log 2>&1 &
for i in $(seq 1 30); do curl -s http://127.0.0.1:11434/api/tags >/dev/null && break; sleep 1; done
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}" --proxy-headers --forwarded-allow-ips='*'
