#!/bin/bash
# Build the folder that gets uploaded to the Hugging Face Space.
# usage: bash deploy/hf-space/prepare.sh <your-hf-username>
set -e
HF_USER="$1"
[ -z "$HF_USER" ] && { echo "usage: bash deploy/hf-space/prepare.sh <your-hf-username>"; exit 1; }
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; HERE="$ROOT/deploy/hf-space"; OUT="$HERE/build"
rm -rf "$OUT"; mkdir -p "$OUT/app/static" "$OUT/tutor"
cp "$HERE/Dockerfile" "$HERE/start.sh" "$HERE/README.md" "$OUT/"
sed -i '' "s#__MODEL_URL__#https://huggingface.co/$HF_USER/dsa-tutor-dpo-GGUF/resolve/main/dsa-tutor-dpo.Q4_K_M.gguf#" "$OUT/Dockerfile"
cp "$ROOT/training/dpo/out/Modelfile.dpo" "$OUT/"
cp "$ROOT/app/server.py" "$ROOT/app/index.html" "$OUT/app/"
cp "$ROOT/app/static/"* "$OUT/app/static/"
cp "$ROOT/tutor/"*.py "$ROOT/tutor/index.npy" "$OUT/tutor/"
cp "$ROOT/gen_personalization.py" "$ROOT/notes_chunks.jsonl" "$OUT/"
echo "ready: $OUT"; du -sh "$OUT"
