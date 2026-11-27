"""Session 4 checks: the governance agent proposes — and can only propose."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import connect
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # no key, no network
    seed_module.load()


def _count(sql):
    conn = connect()
    n = conn.execute(sql).fetchone()[0]
    conn.close()
    return n


def test_triage_covers_the_whole_orphan_queue():
    body = client.post("/agent/triage", json={}).json()
    assert body["count"] == 24 and len(body["proposals"]) == 24
    for p in body["proposals"]:
        assert p["identity_id"] and p["identity_name"]
        assert p["draft_message"]  # every proposal carries a draft
        assert isinstance(p["evidence"], list)


def test_triage_proposal_carries_owner_confidence_evidence_and_draft():
    proposals = client.post("/agent/triage", json={}).json()["proposals"]
    legacy = next(p for p in proposals
                  if p["identity_name"].startswith("legacy-billing"))
    assert legacy["proposed_owner"]["owner_id"] == "own-01"
    assert legacy["confidence"] == 92 and legacy["evidence"]
    assert "Priya Nair" in legacy["draft_message"]
    assert "legacy-billing" in legacy["draft_message"]


def test_triage_no_evidence_means_no_invented_owner():
    proposals = client.post("/agent/triage", json={}).json()["proposals"]
    scary = next(p for p in proposals if p["identity_name"] == "mcp-orphan-4")
    assert scary["proposed_owner"] is None and scary["confidence"] == 0
    assert "Investigation needed" in scary["draft_message"]


def test_agent_never_assigns():
    before = _count("SELECT COUNT(*) FROM assignment")
    client.post("/agent/triage", json={})
    assert _count("SELECT COUNT(*) FROM assignment") == before
    assert client.get("/stats").json()["orphans"] == 24
    assert client.get("/identities/nhi-008").json()["status"] == "orphan"


def test_agent_writes_audit_rows_for_its_proposals():
    client.post("/agent/triage", json={})
    n = _count("SELECT COUNT(*) FROM audit_log WHERE actor='agent'"
               " AND action='propose_owner'")
    assert n == 24


def test_triage_limit():
    body = client.post("/agent/triage", json={"limit": 5}).json()
    assert body["count"] == 5
    # riskiest first: a critical-privilege orphan leads the queue
    assert body["proposals"][0]["privilege_level"] == "critical"
