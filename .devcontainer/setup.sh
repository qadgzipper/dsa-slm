#!/bin/bash
# Runs once when the codespace is created: install Ollama, download the DSA Tutor model, build the notes index.
set -e
cd "$(dirname "$0")/.."
echo "== installing tools"
sudo apt-get update -qq && sudo apt-get install -y -qq zstd curl > /dev/null
pip install --quiet numpy
curl -fsSL https://ollama.com/install.sh | sh

echo "== starting Ollama"
(ollama serve > /tmp/ollama.log 2>&1 &)
for i in $(seq 1 60); do curl -sf http://127.0.0.1:11434/api/tags > /dev/null && break; sleep 1; done

echo "== downloading the DSA Tutor model (1.9 GB)"
mkdir -p "$HOME/models"
curl -L --fail -o "$HOME/models/dsa-tutor-dpo.Q4_K_M.gguf" \
  https://huggingface.co/Thiru-gh/dsa-tutor-dpo-GGUF/resolve/main/dsa-tutor-dpo.Q4_K_M.gguf
sed "s#^FROM .*#FROM $HOME/models/dsa-tutor-dpo.Q4_K_M.gguf#" training/dpo/out/Modelfile.dpo > /tmp/Modelfile.dpo
ollama create dsa-tutor-dpo -f /tmp/Modelfile.dpo
rm -f "$HOME/models/dsa-tutor-dpo.Q4_K_M.gguf"   # Ollama keeps its own copy

echo "== downloading the embedding model and building the notes index"
ollama pull embeddinggemma
[ -f tutor/index.npy ] || python3 tutor/rag.py build
echo "== setup finished"
