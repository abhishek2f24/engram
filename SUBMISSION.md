# Devpost Submission Draft — Engram

**Track:** MemoryAgent
**Tagline:** The agent whose brain you can watch — persistent typed memory with live contradiction resolution, powered by Qwen Cloud.

## Inspiration
Every assistant has amnesia. Even "memory" features are opaque blobs you can't inspect, correct, or trust. We made memory a first-class, *visible* artifact: you watch the agent learn, reinforce, and revise its beliefs about you in real time.

## What it does
Engram chats like any assistant, but every turn qwen3-max distills your message into atomic typed memories (fact / preference / event / relation) with entities and importance. text-embedding-v4 vectors power hybrid recall (similarity × 30-day-half-life decay × importance) injected into every reply. Near-duplicates reinforce instead of duplicating. When you contradict yourself ("I moved to Bangalore"), qwen3-max judges supersession: the stale memory is kept, struck through, and linked to its replacement — full provenance, all rendered as a live force-directed memory graph. Restart the server a week later: it remembers.

## How we built it
FastAPI + SQLite memory engine (Python), zero-dependency canvas graph UI. Four distinct Qwen Cloud calls per turn: chat, JSON-mode extraction, JSON-mode contradiction judging, embeddings — all via the OpenAI-compatible DashScope intl endpoint. Deployed on Alibaba Cloud ECS (Singapore) via Docker (`deploy/`). A deterministic mock mode + 10 pytest tests keep the engine verifiable offline.

## Challenges / Accomplishments / What we learned
Tuning the contradiction pipeline (entity overlap + cosine gate before the LLM judge keeps it cheap and precise); making decay, reinforcement and supersession composable in one scoring function; learning that memory legibility — *seeing* what the agent believes — changes how much you trust it.

## What's next
Engram's engine is an embeddable Python module: memory-as-a-service for any Qwen agent, multi-user namespaces, episodic→semantic consolidation jobs, and a memory-edit UI (right-click a node to correct the agent's belief).

**Built with:** qwen3-max, text-embedding-v4, Qwen Cloud (DashScope), Alibaba Cloud ECS, FastAPI, SQLite, Python, Docker.
**Links:** GitHub repo (public, MIT) · Live demo URL (Alibaba Cloud) · YouTube video.

---

# 3-Minute Video Script

**0:00–0:20 — Hook.** Screen: ChatGPT-style chat. "Every AI assistant forgets you. And the ones that 'remember'? You can't see what they remember, or fix it when it's wrong. This is Engram — the agent whose brain you can watch." Cut to the live graph UI.

**0:20–1:00 — Teach it.** Type: "I'm Abhishek, I live in Pune and I work at Acme as a backend engineer. I love filter coffee." Narrate as memory nodes pop into the graph, color-coded by type, entities (Pune, Acme) linking up. Point at the event log: "＋ memorized…". "qwen3-max extracts atomic typed memories; text-embedding-v4 indexes them."

**1:00–1:30 — Kill it, prove persistence.** Kill the server on camera, restart, hard-refresh. Ask: "What do you remember about me?" → grounded answer citing all facts. "Memory survives sessions — it's a store, not a context window."

**1:30–2:10 — The money shot: contradiction.** Type: "Update — I moved to Bangalore last month." The Pune memory turns grey, struck through, red dashed edge to its replacement. "Engram doesn't delete beliefs — it supersedes them with provenance. Ask it where I used to live: it knows that too." Also show reinforcement: repeat the coffee preference, node grows.

**2:10–2:40 — Under the hood.** Architecture diagram (README). "Four Qwen Cloud calls per turn — chat, extraction, contradiction judging, embeddings — on the OpenAI-compatible DashScope endpoint, deployed on Alibaba Cloud ECS in Singapore." Flash the `/api/health` response + ECS console as deployment proof.

**2:40–3:00 — Close.** "Memory you can see is memory you can trust. The engine is open source, MIT, and embeddable in any Qwen agent. Engram — MemoryAgent track." Show repo URL.

---

# Submission checklist
- [ ] Public GitHub repo (push this folder; MIT license included)
- [ ] Alibaba Cloud deployment + proof (ECS console screenshot, live URL, `/api/health` showing live model)
- [ ] Architecture diagram (export README ASCII to an image, or draw.io)
- [ ] Video < 3 min on YouTube (script above)
- [ ] Devpost form: description above + track = MemoryAgent
- [ ] Optional blog post (dev.to) for the $500 Blog Prize
