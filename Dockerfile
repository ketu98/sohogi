# Sohogi Space with its own Ollama, in one container.
# Built for Hugging Face Spaces (Docker, free CPU: 2 vCPU / 16 GB RAM); also runs on any Docker host with >= 8 GB RAM.
FROM python:3.13-slim
ARG SOHOGI_OLLAMA_MODEL=qwen3:4b
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    SOHOGI_OLLAMA_URL=http://127.0.0.1:11434 SOHOGI_OLLAMA_MODEL=${SOHOGI_OLLAMA_MODEL} SOHOGI_ASK_SPACE=on SOHOGI_ASK_LIMIT_PER_HOUR=10 \
    OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MODELS=/home/user/ollama-models HOME=/home/user PORT=7860
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates zstd && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL https://ollama.com/install.sh | sh
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user . .
USER user
# Bake the model into the image so a restart doesn't re-download it (~2.5 GB).
RUN (ollama serve >/tmp/ollama-build.log 2>&1 &) && sleep 6 && ollama pull ${SOHOGI_OLLAMA_MODEL}
EXPOSE 7860
CMD ["sh", "start.sh"]
