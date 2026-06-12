"""Engram — FastAPI app. Chat with persistent memory + live memory graph."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import llm
from .memory import MemoryStore

DB_PATH = os.getenv("ENGRAM_DB", "engram.db")

app = FastAPI(title="Engram", version="1.0.0")
store = MemoryStore(DB_PATH)
STATIC = Path(__file__).parent / "static"

SYSTEM_PROMPT = """You are Engram, an assistant with persistent long-term memory.
Use the memories below naturally — reference them when relevant, never invent memories.
If asked what you remember, summarize them faithfully.

Relevant memories about the user:
{memories}"""


class ChatIn(BaseModel):
    message: str
    session_id: str | None = None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "mock_mode": llm.MOCK_MODE,
            "chat_model": llm.CHAT_MODEL, "embed_model": llm.EMBED_MODEL,
            "endpoint": llm.QWEN_BASE_URL}


@app.post("/api/chat")
def chat(body: ChatIn):
    session_id = body.session_id or uuid.uuid4().hex[:8]
    recalled = store.recall(body.message, k=6)
    mem_block = "\n".join(f"- {m.text}" for m in recalled) or "- (no memories yet)"
    reply = llm.chat([
        {"role": "system", "content": SYSTEM_PROMPT.format(memories=mem_block)},
        {"role": "user", "content": body.message},
    ])
    result = store.ingest(body.message, session_id)
    return {
        "session_id": session_id,
        "reply": reply,
        "recalled": [m.to_dict() for m in recalled],
        "memory_events": {
            "added": [m.to_dict() for m in result["added"]],
            "reinforced": [m.to_dict() for m in result["reinforced"]],
            "superseded": [{"old": o.to_dict(), "new": n.to_dict()}
                           for o, n in result["superseded"]],
        },
    }


@app.get("/api/memories")
def memories():
    return {"memories": [m.to_dict() for m in store.all_memories()]}


@app.get("/api/graph")
def graph():
    return store.graph()


@app.get("/api/recall")
def recall(q: str, k: int = 6):
    return {"results": [m.to_dict() for m in store.recall(q, k=k)]}
