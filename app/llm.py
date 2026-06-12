"""Qwen Cloud client layer.

Talks to Qwen models on Alibaba Cloud Model Studio (DashScope) via the
OpenAI-compatible endpoint. Set QWEN_API_KEY (or DASHSCOPE_API_KEY) to go live;
otherwise MOCK_MODE kicks in with deterministic local behavior so the whole app
runs and tests pass without credentials.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from typing import Any

QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1")
QWEN_API_KEY = os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY") or ""
CHAT_MODEL = os.getenv("QWEN_CHAT_MODEL", "qwen3-max")
EMBED_MODEL = os.getenv("QWEN_EMBED_MODEL", "text-embedding-v4")
EMBED_DIM = 64  # mock dim; live model returns its own dim — engine is dim-agnostic

MOCK_MODE = not QWEN_API_KEY

_client = None


def client():
    global _client
    if _client is None:
        from openai import OpenAI  # lazy import so mock mode needs no SDK
        _client = OpenAI(api_key=QWEN_API_KEY, base_url=QWEN_BASE_URL)
    return _client


# ---------------------------------------------------------------- embeddings

def embed(text: str) -> list[float]:
    if MOCK_MODE:
        return _mock_embed(text)
    resp = client().embeddings.create(model=EMBED_MODEL, input=text)
    return resp.data[0].embedding


def _mock_embed(text: str) -> list[float]:
    """Deterministic bag-of-token-hash embedding. Similar texts -> similar vectors."""
    vec = [0.0] * EMBED_DIM
    tokens = re.findall(r"[a-z0-9']+", text.lower())
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % EMBED_DIM] += 1.0
        vec[(h >> 8) % EMBED_DIM] += 0.5
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


# ---------------------------------------------------------------- chat

def chat(messages: list[dict[str, str]], temperature: float = 0.7) -> str:
    if MOCK_MODE:
        return _mock_chat(messages)
    resp = client().chat.completions.create(
        model=CHAT_MODEL, messages=messages, temperature=temperature)
    return resp.choices[0].message.content or ""


def chat_json(messages: list[dict[str, str]]) -> Any:
    """Chat completion that must return JSON; retries once on parse failure."""
    if MOCK_MODE:
        raise RuntimeError("chat_json should not be called in mock mode")
    for attempt in range(2):
        resp = client().chat.completions.create(
            model=CHAT_MODEL, messages=messages, temperature=0.1,
            response_format={"type": "json_object"})
        raw = resp.choices[0].message.content or ""
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}|\[.*\]", raw, re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
            if attempt == 1:
                raise
    return None


def _mock_chat(messages: list[dict[str, str]]) -> str:
    user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    sys = next((m["content"] for m in messages if m["role"] == "system"), "")
    mems = re.findall(r"^- (.+)$", sys, re.M)
    if mems and re.search(r"\b(what|who|where|remember|know|recall)\b", user, re.I):
        return ("[mock Qwen] Here's what I remember about you: "
                + "; ".join(mems[:5])
                + ". (Set QWEN_API_KEY for live qwen3-max answers.)")
    return ("[mock Qwen] Got it — I've noted that. Memory engine is live; "
            "set QWEN_API_KEY for real qwen3-max responses.")


# ---------------------------------------------------------------- extraction

EXTRACT_PROMPT = """You are a memory extraction engine. From the user's message, extract atomic,
durable memories worth remembering long-term about the user or their world.
Skip chit-chat, questions, and ephemeral content. Return JSON:
{"memories": [{"text": "<self-contained statement>", "kind": "fact|preference|event|relation",
  "entities": ["<entity>", ...], "importance": 0.0-1.0}]}
Entities are short canonical noun phrases (people, places, orgs, things).
Return {"memories": []} if nothing is memorable."""


def extract_memories(user_msg: str) -> list[dict]:
    if MOCK_MODE:
        return _mock_extract(user_msg)
    out = chat_json([
        {"role": "system", "content": EXTRACT_PROMPT},
        {"role": "user", "content": user_msg},
    ])
    mems = out.get("memories", []) if isinstance(out, dict) else []
    return [m for m in mems if isinstance(m, dict) and m.get("text")]


_FIRST_PERSON = re.compile(r"\b(i|my|me|i'm|i've|we|our)\b", re.I)
_QUESTION = re.compile(r"\?\s*$|^\s*(what|who|where|when|why|how|do you|can you)\b", re.I)


def _mock_extract(user_msg: str) -> list[dict]:
    mems = []
    for sent in re.split(r"(?<=[.!;])\s+", user_msg.strip()):
        sent = sent.strip().rstrip(".!;")
        if len(sent) < 8 or _QUESTION.search(sent) or not _FIRST_PERSON.search(sent):
            continue
        ents = re.findall(r"\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?\b", sent)
        ents = [e for e in ents if e.lower() not in {"i", "my", "me"}][:4] or ["user"]
        kind = ("preference" if re.search(r"\b(love|like|hate|prefer|favorite|enjoy)\b", sent, re.I)
                else "event" if re.search(r"\b(yesterday|today|last|moved|started|joined|met|went)\b", sent, re.I)
                else "fact")
        mems.append({"text": sent, "kind": kind, "entities": ents, "importance": 0.6})
    return mems


# ---------------------------------------------------------------- contradiction judge

JUDGE_PROMPT = """You judge whether a NEW memory contradicts/supersedes an OLD memory about the same user.
Supersede means the old statement is no longer true given the new one (moved cities, changed jobs,
changed preference). Return JSON: {"supersedes": true|false}"""


def judges_supersedes(new_text: str, old_text: str) -> bool:
    if MOCK_MODE:
        return _mock_supersedes(new_text, old_text)
    out = chat_json([
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": f"OLD: {old_text}\nNEW: {new_text}"},
    ])
    return bool(isinstance(out, dict) and out.get("supersedes"))


_CHANGE = re.compile(r"\b(now|moved|no longer|anymore|instead|switched|changed|new)\b", re.I)


def _mock_supersedes(new_text: str, old_text: str) -> bool:
    if new_text.strip().lower() == old_text.strip().lower():
        return False
    return bool(_CHANGE.search(new_text))
