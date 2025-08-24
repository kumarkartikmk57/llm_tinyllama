# KartZ LLM - All-in-one container (API + UI + Local CPU model backend)
FROM python:3.11-slim

# System deps (build llama-cpp if wheel not available)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python deps
COPY requirements.txt ./
# Force CPU build (no CUDA). BLAS can be enabled if desired.
ENV CMAKE_ARGS="-DLLAMA_BLAS=OFF -DLLAMA_CUBLAS=OFF"
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY app ./app
COPY templates ./templates
COPY static ./static

# Optionally include a local model file from build context (place under ./models)
#COPY models/ /models/
RUN ls -lh /models || true

# Data and model directories
RUN mkdir -p /data/sessions /data/logs /models

# Download a default CPU chat model at build time (override via --build-arg MODEL_URL=...)
ARG MODEL_URL="https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q8_0.gguf"
#ARG MODEL_URL="https://huggingface.co/TheBloke/deepseek-coder-6.7B-instruct-GGUF/resolve/main/deepseek-coder-6.7b-instruct.Q2_K.gguf?download=true"
RUN if [ ! -f /models/model.gguf ]; then \
      echo "Downloading model from $MODEL_URL" && \
      curl -L --fail --retry 5 --retry-delay 5 -o /models/model.gguf "$MODEL_URL"; \
    else \
      echo "Using local model at /models/model.gguf"; \
    fi && ls -lh /models/model.gguf

ENV DATA_DIR=/data
# Change MODEL_PATH to the filename you copy or mount at /models
ENV MODEL_PATH=/models/model.gguf
ENV N_THREADS=4
ENV N_CTX=2048

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]