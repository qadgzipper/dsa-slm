#!/bin/zsh
# Answer only the new questions (the runner skips ones already answered), one model at a time, with rests.
cd "$(dirname "$0")/.."
rest() { ollama stop "$1" >/dev/null 2>&1; echo "--- resting 120s"; sleep 120; }
python3 -I eval/run_eval.py dsa-tutor;               rest dsa-tutor
python3 -I eval/run_eval.py dsa-tutor --system;      rest dsa-tutor
python3 -I eval/run_eval.py qwen2.5:3b;              rest qwen2.5:3b
python3 -I eval/run_eval.py qwen2.5:3b --system;     rest qwen2.5:3b
python3 -I eval/run_eval.py granite3.3:2b;           rest granite3.3:2b
python3 -I eval/run_eval.py granite3.3:2b --system;  ollama stop granite3.3:2b
ollama stop embeddinggemma
echo ALL DONE
