# 🧠 Engram — the agent whose brain you can watch

**Track: MemoryAgent** · Global AI Hackathon Series with Qwen Cloud

Engram is an assistant with a *visible*, persistent long-term memory. Every message is distilled by
**qwen3-max** into atomic typed memories (facts, preferences, events, relations), embedded with
**text-embedding-v4**, and written into a memory store that supports time-decay recall, duplicate
consolidation, and **contradiction supersession with provenance** — and the whole thing is rendered
as a live force-directed memory graph that grows, rewires, and strikes out stale beliefs as you talk.

Close the tab, restart the server, come back next week: Engram still knows you.

## Architecture

```
┌──────────────┐   POST /api/chat    ┌──────────────────────────────────────────┐
│  Browser UI  │ ──────────────────► │  FastAPI (app/main.py)                   │
│  chat + live │ ◄────────────────── │                                          │
│ memory graph │  graph + mem events │  1. recall(query) ── hybrid score:       │
└──────────────┘                     │     cosine × time-decay × importance     │
        GET /api/graph               │  2. answer with memories in context      │
                                     │  3. ingest(msg):                         │
                                     │     extract → dedupe/consolidate →       │
                                     │     contradiction-judge → embed → store  │
                                     └───────┬──────────────────────┬───────────┘
                                             │                      │
                              ┌──────────────▼───────┐   ┌──────────▼─────────┐
                              │ Qwen Cloud (DashScope│   │ SQLite memory store│
                              │ OpenAI-compatible)   │   │ typed memories,    │
                              │ · qwen3-max  chat,   │   │ embeddings, entity │
                              │   extraction, judge  │   │ links, supersession│
                              │ · text-embedding-v4  │   │ provenance         │
                              └──────────────────────┘   └────────────────────┘
                       Deployed on Alibaba Cloud ECS / Serverless App Engine
```

## Memory engine (app/memory.py)

- **Extraction**: qwen3-max turns a message into atomic memories `{text, kind, entities, importance}`.
- **Consolidation**: near-duplicates (cosine ≥ 0.92) reinforce the existing memory (importance ↑, counter ↑) instead of re-inserting.
- **Contradiction supersession**: a new memory that overlaps entities + semantics with an old one is judged by qwen3-max; if it supersedes, the old memory is kept but marked `superseded_by` — full provenance, visible as a red dashed edge in the graph.
- **Recall**: `cosine × exp-decay(half-life 30d) × importance`, active memories only, injected into the system prompt.

## Run it

```bash
pip install -r requirements.txt

# Mock mode (no credentials, deterministic local LLM/embeddings):
uvicorn app.main:app --reload          # → http://localhost:8000

# Live mode (Qwen Cloud / Alibaba Cloud Model Studio):
cp .env.example .env                   # set QWEN_API_KEY=sk-...
export QWEN_API_KEY=sk-...             # key from Model Studio console
uvicorn app.main:app
```

Tests (offline, mock mode): `python -m pytest tests -q` — 10 tests covering extraction,
consolidation, supersession, decay, persistence, and the API.

## Qwen Cloud usage

| Call | Model | Purpose |
|---|---|---|
| `chat.completions` | `qwen3-max` | conversational answers grounded in recalled memories |
| `chat.completions` (JSON mode) | `qwen3-max` | structured memory extraction |
| `chat.completions` (JSON mode) | `qwen3-max` | contradiction/supersession judging |
| `embeddings` | `text-embedding-v4` | memory + query vectors for recall |

Endpoint: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` (OpenAI-compatible). See `app/llm.py`.

## Deploy to Alibaba Cloud

`deploy/` contains a Dockerfile and an ECS bootstrap script. Recommended: Singapore region ECS
(t6 burstable is plenty) or Serverless App Engine; the DashScope intl endpoint is region-local.

## License

MIT — see [LICENSE](LICENSE).
