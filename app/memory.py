"""Engram memory engine.

SQLite-backed long-term memory with:
- typed atomic memories (fact / preference / event / relation) + entity links
- embedding recall: cosine x exponential time-decay x importance
- contradiction supersession with provenance (old memory kept, linked to replacement)
- consolidation: near-duplicate reinforcement instead of re-insertion
"""

from __future__ import annotations

import json
import math
import sqlite3
import time
import uuid
from dataclasses import dataclass, field

from . import llm

DECAY_HALF_LIFE_DAYS = 30.0
DUP_THRESHOLD = 0.92       # cosine above this = same memory, reinforce
CONFLICT_THRESHOLD = 0.55  # cosine above this + shared entity = candidate contradiction

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
  id TEXT PRIMARY KEY,
  text TEXT NOT NULL,
  kind TEXT NOT NULL,
  entities TEXT NOT NULL,        -- json list
  importance REAL NOT NULL,
  embedding TEXT NOT NULL,       -- json list
  created_at REAL NOT NULL,
  last_seen REAL NOT NULL,
  reinforcements INTEGER NOT NULL DEFAULT 0,
  superseded_by TEXT,            -- id of replacing memory
  session_id TEXT NOT NULL
);
"""


@dataclass
class Memory:
    id: str
    text: str
    kind: str
    entities: list[str]
    importance: float
    embedding: list[float]
    created_at: float
    last_seen: float
    reinforcements: int = 0
    superseded_by: str | None = None
    session_id: str = ""
    score: float = field(default=0.0, compare=False)

    @property
    def active(self) -> bool:
        return self.superseded_by is None

    def to_dict(self, with_embedding: bool = False) -> dict:
        d = {
            "id": self.id, "text": self.text, "kind": self.kind,
            "entities": self.entities, "importance": round(self.importance, 3),
            "created_at": self.created_at, "last_seen": self.last_seen,
            "reinforcements": self.reinforcements,
            "superseded_by": self.superseded_by, "session_id": self.session_id,
            "score": round(self.score, 4),
        }
        if with_embedding:
            d["embedding"] = self.embedding
        return d


def cosine(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


class MemoryStore:
    def __init__(self, db_path: str = "engram.db"):
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.execute(SCHEMA)
        self.db.commit()

    # ------------------------------------------------------------ persistence

    def _row_to_mem(self, row) -> Memory:
        return Memory(
            id=row[0], text=row[1], kind=row[2], entities=json.loads(row[3]),
            importance=row[4], embedding=json.loads(row[5]), created_at=row[6],
            last_seen=row[7], reinforcements=row[8], superseded_by=row[9],
            session_id=row[10])

    def all_memories(self, include_superseded: bool = True) -> list[Memory]:
        q = "SELECT * FROM memories" + ("" if include_superseded else " WHERE superseded_by IS NULL")
        return [self._row_to_mem(r) for r in self.db.execute(q + " ORDER BY created_at")]

    def _insert(self, m: Memory) -> None:
        self.db.execute(
            "INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (m.id, m.text, m.kind, json.dumps(m.entities), m.importance,
             json.dumps(m.embedding), m.created_at, m.last_seen,
             m.reinforcements, m.superseded_by, m.session_id))
        self.db.commit()

    # ------------------------------------------------------------ ingestion

    def ingest(self, user_msg: str, session_id: str, now: float | None = None) -> dict:
        """Extract memories from a user message; consolidate, judge contradictions, store.

        Returns {"added": [...], "reinforced": [...], "superseded": [(old, new), ...]}.
        """
        now = now or time.time()
        added, reinforced, superseded = [], [], []
        for raw in llm.extract_memories(user_msg):
            text = raw["text"].strip()
            emb = llm.embed(text)
            active = [m for m in self.all_memories(include_superseded=False)]

            # consolidation: near-duplicate -> reinforce existing memory
            dup = next((m for m in active if cosine(emb, m.embedding) >= DUP_THRESHOLD), None)
            if dup:
                dup.reinforcements += 1
                dup.last_seen = now
                dup.importance = min(1.0, dup.importance + 0.1)
                self.db.execute(
                    "UPDATE memories SET reinforcements=?, last_seen=?, importance=? WHERE id=?",
                    (dup.reinforcements, dup.last_seen, dup.importance, dup.id))
                self.db.commit()
                reinforced.append(dup)
                continue

            new = Memory(
                id=uuid.uuid4().hex[:12], text=text, kind=raw.get("kind", "fact"),
                entities=[e.strip() for e in raw.get("entities", []) if e.strip()],
                importance=float(raw.get("importance", 0.5)), embedding=emb,
                created_at=now, last_seen=now, session_id=session_id)

            # contradiction check against semantically-close, entity-overlapping memories
            new_ents = {e.lower() for e in new.entities}
            for old in active:
                if not new_ents & {e.lower() for e in old.entities}:
                    continue
                if cosine(emb, old.embedding) < CONFLICT_THRESHOLD:
                    continue
                if llm.judges_supersedes(new.text, old.text):
                    old.superseded_by = new.id
                    self.db.execute(
                        "UPDATE memories SET superseded_by=? WHERE id=?", (new.id, old.id))
                    superseded.append((old, new))
            self._insert(new)
            added.append(new)
        return {"added": added, "reinforced": reinforced, "superseded": superseded}

    # ------------------------------------------------------------ recall

    def recall(self, query: str, k: int = 6, now: float | None = None) -> list[Memory]:
        """Hybrid retrieval: cosine x recency decay x importance, active memories only."""
        now = now or time.time()
        q_emb = llm.embed(query)
        scored = []
        for m in self.all_memories(include_superseded=False):
            sim = cosine(q_emb, m.embedding)
            age_days = max(0.0, (now - m.last_seen) / 86400.0)
            decay = 0.5 ** (age_days / DECAY_HALF_LIFE_DAYS)
            m.score = sim * (0.5 + 0.5 * decay) * (0.5 + 0.5 * m.importance)
            scored.append(m)
        scored.sort(key=lambda m: m.score, reverse=True)
        return [m for m in scored[:k] if m.score > 0.05]

    # ------------------------------------------------------------ graph

    def graph(self) -> dict:
        """Nodes (memories + entities) and edges for the live UI."""
        mems = self.all_memories()
        nodes, edges, ents = [], [], {}
        for m in mems:
            nodes.append({"id": m.id, "type": "memory", "kind": m.kind, "label": m.text,
                          "importance": m.importance, "active": m.active,
                          "reinforcements": m.reinforcements})
            if m.superseded_by:
                edges.append({"from": m.id, "to": m.superseded_by, "type": "superseded_by"})
            for e in m.entities:
                key = e.lower()
                if key not in ents:
                    ents[key] = {"id": "ent:" + key, "type": "entity", "label": e}
                edges.append({"from": m.id, "to": ents[key]["id"], "type": "mentions"})
        return {"nodes": nodes + list(ents.values()), "edges": edges,
                "stats": {"memories": len(mems),
                          "active": sum(1 for m in mems if m.active),
                          "entities": len(ents)}}
