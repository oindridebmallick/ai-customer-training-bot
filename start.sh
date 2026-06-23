#!/bin/bash
set -e

echo "====================================="
echo " AI Customer Training Bot - Startup"
echo "====================================="

# 1. Start Ollama server in the background
echo "[1/3] Starting Ollama server..."
ollama serve &
OLLAMA_PID=$!

# 2. Wait until Ollama is ready to accept requests
echo "[2/3] Waiting for Ollama to be ready..."
until curl -sf http://localhost:11434/api/tags > /dev/null 2>&1; do
  sleep 1
done
echo "      Ollama is ready!"

# 3. Ensure the model is available (will skip download if already baked in)
echo "[2/3] Verifying qwen2.5:3b model..."
ollama pull qwen2.5:3b
echo "      Model ready!"

# 4. Start FastAPI via uvicorn on Cloud Run's expected port 8080
echo "[3/3] Starting FastAPI on port 8080..."
exec uvicorn api:app --host 0.0.0.0 --port 8080 --workers 1
