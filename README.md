# KartZ LLM

Local-first chatbot with a FastAPI backend, modern web UI, llama.cpp CPU model inference, full conversation logging, persistent sessions, and an all-in-one Docker image. Designed to run entirely offline (air-gapped) and be easy to deploy on a single machine or Kubernetes.

## Features
- 100% local inference with `llama-cpp-python` (CPU)
- Modern, responsive chat UI (no external CDNs or fonts)
- Persistent chat sessions stored on disk
- Full logging of user prompts and assistant responses into a single log file
- Clean REST API for sending messages and retrieving history
- Dockerfile that bundles the API, UI, and model into one container image
- Offline-friendly: can embed a local GGUF model into the image or download one at build time

## Project Structure
```
chatbot/
├── Dockerfile
├── app/
│   ├── __init__.py
│   └── main.py            # FastAPI app, endpoints, model loader, persistence, logging
├── requirements.txt       # Python dependencies
├── static/
│   ├── app.js             # Frontend logic
│   ├── logo.svg           # KartZ LLM logo (SVG)
│   └── style.css          # Styling (no external font)
└── templates/
    └── index.html         # UI template
```

## Runtime Overview
- Name: KartZ LLM
- Web UI: served at `/` by FastAPI
- API endpoints:
  - `POST /api/chat` — send a user message (JSON), get assistant reply (JSON)
  - `GET  /api/history?session_id=...` — retrieve conversation history for a session
  - `POST /api/clear?session_id=...` — clear a session from disk
- Persistence:
  - Sessions: JSON files under `<DATA_DIR>/sessions/`
  - Logs: append-only text log at `<DATA_DIR>/logs/chat.log`
- Model: loaded via `llama-cpp-python` from `MODEL_PATH` (a local GGUF file)

## Configuration (Environment Variables)
- `MODEL_PATH` (default `/models/model.gguf`): absolute path to the local GGUF model inside the container.
- `DATA_DIR` (default `/data`): base directory for session and log storage.
- `N_THREADS` (default `4`): CPU threads used by llama.cpp backend.
- `N_CTX` (default `2048`): context length.

## Build the Docker Image
This Dockerfile supports two ways to provide the model:

1) Online build (downloads model during build)
- The Dockerfile contains a build arg `MODEL_URL` used to download a default TinyLlama GGUF model.
- Build:
  - `docker build -t kartz-llm:latest .`
- Override the model at build time:
  - `docker build -t kartz-llm:latest --build-arg MODEL_URL="https://huggingface.co/.../your-model.gguf" .`

2) Fully offline build (embed your model file)
- Place your GGUF model at `./models/model.gguf` next to the Dockerfile before building.
- Build:
  - `docker build -t kartz-llm:latest .`
- The Dockerfile will copy `./models/model.gguf` into `/models/model.gguf` and skip downloading.

Notes:
- The default `MODEL_URL` in the Dockerfile may point to a TinyLlama Chat GGUF (Q8_0). You can change it to any CPU-compatible GGUF model.
- Ensure you have sufficient disk space and memory for the chosen model.

## Run the Container
Minimal run (ephemeral data):
- `docker run --rm -it -p 8000:8000 kartz-llm:latest`

Recommended (with persistent sessions and logs):
- Windows PowerShell example:
```
docker run --rm -it -p 8000:8000 ^
  -v "C:\Users\karti\Documents\chatbot\data:/data" ^
  kartz-llm:latest
```
- Linux/macOS example:
```
docker run --rm -it -p 8000:8000 \
  -v "$PWD/data:/data" \
  kartz-llm:latest
```

Open the UI at: http://localhost:8000

### Overriding model/config at runtime
```
docker run --rm -it -p 8000:8000 \
  -e MODEL_PATH=/models/model.gguf \
  -e N_THREADS=6 \
  -e N_CTX=2048 \
  kartz-llm:latest
```
If you prefer to mount a model file instead of baking it into the image:
```
docker run --rm -it -p 8000:8000 \
  -v "/path/to/your/model.gguf:/models/model.gguf:ro" \
  -v "$PWD/data:/data" \
  -e MODEL_PATH=/models/model.gguf \
  kartz-llm:latest
```

## Run Locally (without Docker)
Requirements: Python 3.11+, a local GGUF model file, and the dependencies.

1) Install dependencies:
```
pip install -r requirements.txt
```
2) Set environment variables (optional):
```
set MODEL_PATH=C:\path\to\model.gguf           # Windows (PowerShell: $env:MODEL_PATH="...")
export MODEL_PATH=/absolute/path/to/model.gguf   # Linux/macOS
```
3) Start the server:
```
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
4) Open http://localhost:8000

## API Reference
### POST /api/chat
Request body (JSON):
```
{
  "session_id": "optional-session-uuid",
  "message": "Your message text"
}
```
Response body (JSON):
```
{
  "session_id": "stable-session-id",
  "reply": "Assistant reply text"
}
```

### GET /api/history
Query params: `session_id`
Response body (JSON):
```
{
  "session_id": "...",
  "messages": [
    {"role": "system"|"user"|"assistant", "content": "..."},
    ...
  ]
}
```

### POST /api/clear
Query params: `session_id`
Response body:
```
{"ok": true}
```

## Data and Logs
- Sessions: `<DATA_DIR>/sessions/<SESSION_ID>.json`
- Logs: `<DATA_DIR>/logs/chat.log`
  - Appends two lines per exchange (user and assistant) with timestamps and session id

## Prompting and Model
- The server constructs a simple chat-style prompt compatible with many GGUF chat models.
- If you switch to a specific model that prefers a different template, adjust `build_prompt` in `app/main.py` accordingly.

## Kubernetes (high-level)
- Build and push the image to an internal registry accessible by your cluster.
- Use a Deployment with environment variables for `MODEL_PATH`, `N_THREADS`, `N_CTX`, `DATA_DIR`.
- Mount a PersistentVolume to `/data` for sessions/logs.
- Provide the model via a PersistentVolume mounted at `/models` (or bake into image).
- Expose port 8000 via a Service/Ingress.

## Troubleshooting
- Model not found: ensure `MODEL_PATH` points to an existing GGUF file in the container/host.
- High latency: reduce `N_CTX`, or choose a smaller quant/model; tune `N_THREADS`.
- Build issues offline: place your GGUF at `./models/model.gguf` so the Dockerfile skips download.
- Docker on Windows: ensure Docker Desktop is running and switched to Linux containers to build this image.

## License
This repository provides example code and configuration for local LLM usage. Ensure you comply with the license and usage terms of any model you download or include.