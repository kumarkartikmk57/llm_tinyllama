import os
import json
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

# --- App and Directories Setup ---
APP_NAME = "KartZ LLM"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.getenv("DATA_DIR", os.path.join(PROJECT_ROOT, "data"))
SESSIONS_DIR = os.path.join(DATA_DIR, "sessions")
LOGS_DIR = os.path.join(DATA_DIR, "logs")
LOG_FILE = os.path.join(LOGS_DIR, "chat.log")

os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

app = FastAPI(title=APP_NAME)

# Mount static and templates
static_path = os.path.join(PROJECT_ROOT, "static")
templates = Jinja2Templates(directory=os.path.join(PROJECT_ROOT, "templates"))
app.mount("/static", StaticFiles(directory=static_path), name="static")

# --- Model Loader (lazy) ---
_llm = None

def get_llm():
    global _llm
    if _llm is None:
        # Lazy import so UI can run without the model dependency installed
        try:
            from llama_cpp import Llama  # type: ignore
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Model backend not available: {e}")
        model_path = os.getenv("MODEL_PATH", "/models/model.gguf")
        if not os.path.exists(model_path):
            raise HTTPException(status_code=500, detail=f"MODEL_PATH not found at {model_path}")
        n_ctx = int(os.getenv("N_CTX", "2048"))
        n_threads = int(os.getenv("N_THREADS", str(os.cpu_count() or 4)))
        _llm = Llama(
            model_path=model_path,
            n_ctx=n_ctx,
            n_threads=n_threads,
            verbose=False,
        )
    return _llm

# --- Persistence Utilities ---

def session_file(session_id: str) -> str:
    return os.path.join(SESSIONS_DIR, f"{session_id}.json")


def load_history(session_id: str) -> List[Dict[str, str]]:
    path = session_file(session_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    # initialize with system prompt
    return [
        {"role": "system", "content": f"You are {APP_NAME}, a helpful, friendly, and concise AI assistant."}
    ]


def save_history(session_id: str, messages: List[Dict[str, str]]):
    path = session_file(session_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)


def append_log(session_id: str, user_text: str, bot_text: str):
    ts = datetime.utcnow().isoformat()
    line = f"{ts} | session={session_id} | user={user_text}\n{ts} | session={session_id} | assistant={bot_text}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line)

# --- Text Generation ---

def build_prompt(messages: List[Dict[str, str]]) -> str:
    # Simple prompt format compatible with most GGUF chat models
    # You can tweak this to match your model's preferred chat template.
    prompt_lines: List[str] = []
    system_prefix = "[System]"
    user_prefix = "[User]"
    assistant_prefix = "[Assistant]"
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "").strip()
        if role == "system":
            prompt_lines.append(f"{system_prefix} {content}")
        elif role == "assistant":
            prompt_lines.append(f"{assistant_prefix} {content}")
        else:
            prompt_lines.append(f"{user_prefix} {content}")
    prompt_lines.append(f"{assistant_prefix} ")
    return "\n".join(prompt_lines)


def generate_response(messages: List[Dict[str, str]], max_new_tokens: int = 512) -> str:
    llm = get_llm()
    prompt = build_prompt(messages)
    try:
        # llama-cpp python supports calling the instance directly
        out = llm(
            prompt=prompt,
            max_tokens=max_new_tokens,
            temperature=0.7,
            top_p=0.9,
            stop=["[User]", "[System]", "[Assistant]"],
        )
        text = out.get("choices", [{}])[0].get("text", "").strip()
        # Clean possible trailing stop tokens
        for s in ["[User]", "[System]", "[Assistant]"]:
            if text.endswith(s):
                text = text[: -len(s)].rstrip()
        return text
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation error: {e}")

# --- API Models ---

class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str

class ChatReply(BaseModel):
    session_id: str
    reply: str

# --- Routes ---

@app.get("/")
async def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "app_name": APP_NAME})


@app.get("/api/history")
async def get_history(session_id: str):
    return {"session_id": session_id, "messages": load_history(session_id)}


@app.post("/api/chat", response_model=ChatReply)
async def chat_endpoint(payload: ChatRequest):
    # Ensure session id
    session_id = payload.session_id or str(uuid.uuid4())

    # Load and update history
    messages = load_history(session_id)
    messages.append({"role": "user", "content": payload.message})

    # Generate reply
    reply_text = generate_response(messages)

    # Append assistant message and persist
    messages.append({"role": "assistant", "content": reply_text})
    save_history(session_id, messages)

    # Log exchange
    append_log(session_id, payload.message, reply_text)

    return ChatReply(session_id=session_id, reply=reply_text)


@app.post("/api/clear")
async def clear_session(session_id: str):
    path = session_file(session_id)
    if os.path.exists(path):
        os.remove(path)
    return {"ok": True}