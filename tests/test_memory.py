"""Engram memory engine tests — run fully offline in mock mode."""

import os
import time

os.environ.pop("QWEN_API_KEY", None)
os.environ.pop("DASHSCOPE_API_KEY", None)

import pytest

from app import llm
from app.memory import MemoryStore, cosine


@pytest.fixture
def store(tmp_path):
    return MemoryStore(str(tmp_path / "test.db"))


def test_mock_mode_active():
    assert llm.MOCK_MODE is True


def test_embed_deterministic_and_similar():
    a = llm.embed("I live in Pune and work at Acme")
    b = llm.embed("I live in Pune and work at Acme")
    c = llm.embed("quantum chromodynamics lattice gauge")
    assert a == b
    assert cosine(a, b) == pytest.approx(1.0)
    assert cosine(a, c) < 0.3


def test_extraction_skips_questions_and_chitchat():
    assert llm.extract_memories("What do you remember about me?") == []
    mems = llm.extract_memories("I work at Acme Corp as a backend engineer.")
    assert len(mems) == 1
    assert mems[0]["kind"] == "fact"


def test_ingest_and_recall(store):
    store.ingest("I live in Pune. I love filter coffee.", "s1")
    mems = store.all_memories()
    assert len(mems) == 2
    kinds = {m.kind for m in mems}
    assert "preference" in kinds
    hits = store.recall("where does the user live")
    assert any("Pune" in m.text for m in hits)


def test_consolidation_reinforces_duplicates(store):
    store.ingest("I love filter coffee.", "s1")
    r = store.ingest("I love filter coffee.", "s2")
    assert len(r["reinforced"]) == 1
    assert len(r["added"]) == 0
    m = store.all_memories()[0]
    assert m.reinforcements == 1
    assert m.importance > 0.6


def test_contradiction_supersedes_with_provenance(store):
    store.ingest("I live in Pune city.", "s1")
    r = store.ingest("I moved to Bangalore city, I no longer live in Pune.", "s2")
    assert len(r["superseded"]) == 1
    old, new = r["superseded"][0]
    assert "Pune" in old.text and old.superseded_by == new.id
    # superseded memory excluded from recall
    active = store.all_memories(include_superseded=False)
    assert all(m.id != old.id for m in active)
    # but kept in graph with provenance edge
    g = store.graph()
    assert any(e["type"] == "superseded_by" for e in g["edges"])


def test_recall_decay_prefers_recent(store):
    long_ago = time.time() - 365 * 86400
    store.ingest("My favorite city is Pune.", "s1", now=long_ago)
    store.ingest("My favorite restaurant is in Pune.", "s2")
    hits = store.recall("Pune")
    assert hits[0].text == "My favorite restaurant is in Pune"


def test_persistence_across_instances(tmp_path):
    db = str(tmp_path / "p.db")
    MemoryStore(db).ingest("I work at Acme Corp.", "s1")
    fresh = MemoryStore(db)
    assert len(fresh.all_memories()) == 1


def test_graph_shape(store):
    store.ingest("I work at Acme Corp in Pune.", "s1")
    g = store.graph()
    assert g["stats"]["memories"] == 1
    assert g["stats"]["entities"] >= 1
    types = {n["type"] for n in g["nodes"]}
    assert types == {"memory", "entity"}


def test_api_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("ENGRAM_DB", str(tmp_path / "api.db"))
    from importlib import reload
    from app import main as main_mod
    reload(main_mod)
    from fastapi.testclient import TestClient
    c = TestClient(main_mod.app)
    assert c.get("/api/health").json()["mock_mode"] is True
    r = c.post("/api/chat", json={"message": "I live in Pune. I love filter coffee."}).json()
    assert r["reply"]
    assert len(r["memory_events"]["added"]) == 2
    r2 = c.post("/api/chat", json={"message": "What do you remember?",
                                   "session_id": r["session_id"]}).json()
    assert "Pune" in str(r2["recalled"]) or "Pune" in r2["reply"]
    assert c.get("/api/graph").json()["stats"]["memories"] == 2
