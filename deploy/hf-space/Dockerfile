# DSA Tutor on Hugging Face Spaces (Docker, free CPU tier: 2 vCPU, 16 GB RAM)
# The model is downloaded and registered with Ollama at BUILD time, so restarts are quick.
FROM ollama/ollama:latest

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-numpy curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV OLLAMA_MODELS=/opt/ollama-models HOME=/tmp
ARG MODEL_URL=__MODEL_URL__

WORKDIR /app
COPY Modelfile.dpo /app/Modelfile.dpo
RUN mkdir -p /opt/ollama-models \
    && curl -L --fail -o /tmp/model.gguf "$MODEL_URL" \
    && (ollama serve > /tmp/ollama-build.log 2>&1 &) && sleep 8 \
    && sed -i 's#^FROM .*#FROM /tmp/model.gguf#' /app/Modelfile.dpo \
    && ollama create dsa-tutor-dpo -f /app/Modelfile.dpo \
    && ollama pull embeddinggemma \
    && rm -f /tmp/model.gguf \
    && chmod -R a+rwX /opt/ollama-models

COPY . /app

# Spaces run the container as user 1000 and send traffic to port 7860.
# The database lives in /tmp: it resets when the Space restarts (free tier has no persistent disk).
ENV PORT=7860 HOST=0.0.0.0 COOKIE_SAMESITE=None TUTOR_DB=/tmp/tutor.db PYTHONUNBUFFERED=1
# CPU speed-ups: less text for the model to read, model kept in memory, one request at a time
ENV TUTOR_NUM_CTX=2048 TUTOR_NOTE_CHARS=600 TUTOR_HISTORY=2 TUTOR_NUM_PREDICT=600 \
    OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=2
EXPOSE 7860
ENTRYPOINT []
CMD ["bash", "/app/start.sh"]
