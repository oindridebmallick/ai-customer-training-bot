# ==============================================================
# AI Customer Training Bot - Cloud Run GPU Dockerfile
# Base: ollama/ollama (includes CUDA 12.x drivers)
# ==============================================================

FROM ollama/ollama:latest

# ── System dependencies ────────────────────────────────────────
RUN apt-get update && apt-get install -y \
    python3.11 \
    python3-pip \
    python3.11-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Make python3.11 the default python3
RUN update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1 \
    && update-alternatives --install /usr/bin/pip pip /usr/bin/pip3 1

# ── Pre-pull the Qwen 2.5 3B model into the image ─────────────
# (Downloads weights at build time so cold start is instant)
RUN ollama serve & \
    sleep 5 && \
    ollama pull qwen2.5:3b && \
    pkill ollama || true

# ── Python dependencies ────────────────────────────────────────
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Application files ──────────────────────────────────────────
COPY api.py .
COPY knowledge/ ./knowledge/

# ── Startup script ─────────────────────────────────────────────
COPY start.sh /start.sh
RUN chmod +x /start.sh

# ── Cloud Run expects port 8080 ────────────────────────────────
EXPOSE 8080

# ── Health check ───────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/ || exit 1

ENTRYPOINT ["/start.sh"]
