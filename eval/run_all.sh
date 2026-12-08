#!/bin/zsh
# Full benchmark, one model at a time, with rests so a fanless laptop stays cool.
cd "$(dirname "$0")/.."
rest() { ollama stop "$1" >/dev/null 2>&1; echo "--- resting 180s"; sleep 180; }

python3 -I eval/run_eval.py qwen2.5:3b;               rest qwen2.5:3b
python3 -I eval/run_eval.py dsa-tutor --system;        rest dsa-tutor
python3 -I eval/run_eval.py qwen2.5:3b --system;       rest qwen2.5:3b
ollama pull granite3.3:2b
python3 -I eval/run_eval.py granite3.3:2b;             rest granite3.3:2b
python3 -I eval/run_eval.py granite3.3:2b --system;    rest granite3.3:2b
python3 -I eval/run_eval.py dsa-tutor --cpu --limit 15; ollama stop dsa-tutor
ollama stop embeddinggemma
echo ALL DONE
