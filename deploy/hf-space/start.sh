#!/bin/bash
# Start Ollama, wait until it answers, warm the tutor model, then start the web app.
ollama serve > /tmp/ollama.log 2>&1 &
for i in $(seq 1 90); do curl -sf http://127.0.0.1:11434/api/tags > /dev/null && break; sleep 1; done
curl -s http://127.0.0.1:11434/api/generate \
  -d '{"model":"dsa-tutor-dpo","prompt":"hi","stream":false,"keep_alive":"24h","options":{"num_predict":1}}' > /dev/null || true
exec python3 /app/app/server.py
