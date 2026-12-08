#!/bin/bash
# Runs every time the codespace starts: start Ollama and the app in the background.
cd "$(dirname "$0")/.."
pgrep -x ollama > /dev/null || (OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 setsid nohup ollama serve > /tmp/ollama.log 2>&1 &)
for i in $(seq 1 60); do curl -sf http://127.0.0.1:11434/api/tags > /dev/null && break; sleep 1; done
# warm the model so the first visitor doesn't wait for it to load
curl -s http://127.0.0.1:11434/api/generate -d '{"model":"dsa-tutor-dpo","prompt":"hi","stream":false,"keep_alive":-1,"options":{"num_predict":1}}' > /dev/null || true
if ! pgrep -f "app/server.py" > /dev/null; then
  HOST=0.0.0.0 PORT=8000 TUTOR_NUM_CTX=2048 TUTOR_NOTE_CHARS=600 TUTOR_HISTORY=2 TUTOR_NUM_PREDICT=600 \
    setsid nohup python3 app/server.py > /tmp/dsa-tutor.log 2>&1 &
fi
echo "DSA Tutor is starting on port 8000 (logs: /tmp/dsa-tutor.log)"
