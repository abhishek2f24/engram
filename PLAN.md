# Qwen Cloud Hackathon — Plan

Hackathon: Global AI Hackathon Series with Qwen Cloud (https://qwencloud-hackathon.devpost.com/)
Deadline: **July 9, 2026, 2:00 PM PDT** (= July 10, 2:30 AM IST). Winners Aug 7.

## Confirmed requirements (verified June 12, 2026)
- Use **Qwen models on Qwen Cloud** (Alibaba Cloud Model Studio / DashScope). OpenAI-compatible API:
  - Base URL (Singapore/intl): `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`
  - Auth: `DASHSCOPE_API_KEY` from Model Studio console. Free hackathon credits via coupon form (links on the Resources tab).
  - Models: `qwen3-max`, `qwen3.5-plus`, `qwen3.5-flash`, `qwen3-coder-plus`, `text-embedding-v4`, `qwq-plus`.
- Submission package: public open-source GitHub repo (license required), text description + track selection,
  **proof of Alibaba Cloud deployment** (code demonstrating cloud usage), **architecture diagram**,
  **demo video < 3 min** (YouTube/Vimeo/Youku). Optional blog post → Blog Prize ($500 x10).
- Judging: Innovation & AI creativity 30% • Technical depth 30% • Problem value & impact 25% • Presentation & docs 15%.
- Eligibility: India **not** in restricted-jurisdiction list → eligible (sanctioned countries excluded; Alibaba/Devpost staff excluded).
- Prizes: 5 track winners ($7,000 cash + $3,000 credits), 10 honorable mentions ($500 + $500), 10 blog awards ($500 + $500).

## Track: MemoryAgent
"Autonomous agents with persistent, queryable memory across multi-turn interactions."
Why: solo-buildable, no hardware (EdgeAgent) or heavy video credits (Showrunner); memory engines let us show real
engineering depth, and a *visible* memory makes a killer 3-minute demo.

## Concept: **Engram — the agent whose brain you can watch**
A persistent-memory assistant with a glass skull. Every conversation turn, Qwen extracts atomic typed memories
(facts / preferences / events / relations), embeds them, and writes them into a long-term store with:
- **Hybrid recall**: cosine similarity x exponential time-decay x importance, injected into the prompt.
- **Contradiction resolution**: new memories that conflict with old ones *supersede* them with full provenance
  ("user moved Pune → Bangalore" keeps the old fact, struck through, linked to its replacement).
- **Consolidation**: near-duplicates merge; importance reinforces on repeated mention.
- **Live memory graph UI**: entities and memories rendered as a force-directed graph that visibly grows,
  rewires, and strikes out superseded beliefs in real time. Memory is queryable ("what do you know about my job?").

Qwen usage (innovation criterion): `qwen3-max` for chat + structured memory extraction + contradiction judging;
`text-embedding-v4` for recall; deployed against DashScope intl endpoint; app hosted on Alibaba Cloud.

## Judging mapping
- Technical depth 30% → real memory engine (decay, supersession, consolidation, hybrid retrieval), tests, clean FastAPI architecture.
- Innovation 30% → memory as a *first-class visible artifact*; multi-stage Qwen pipeline (extract → judge → embed → recall).
- Impact 25% → memory is the #1 missing primitive in assistants; engine is an embeddable Python module, app is just the showcase.
- Presentation 15% → 3-min scripted demo (SUBMISSION.md), architecture diagram, README, blog post for the side prize.

## Build plan → Jul 9
- **Jun 12 (done)**: requirements verified; full app built (FastAPI + memory engine + graph UI), mock mode, tests passing.
- **Jun 13–20**: Alibaba Cloud account + Model Studio key + hackathon credit coupon; live-test against `qwen3-max`/`text-embedding-v4`; tune extraction prompts.
- **Jun 21–28**: deploy to Alibaba Cloud (ECS or Serverless App Engine, Singapore region); capture deployment proof (console screenshots + deploy script in repo).
- **Jun 29–Jul 5**: polish UI, record 3-min video per script, write blog post (dev.to) for Blog Prize.
- **Jul 6–8**: Devpost form, architecture diagram export, final repo cleanup, submit. Buffer day Jul 8.
