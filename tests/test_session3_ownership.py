"""Session 3 checks: rule engine (5 rules) + human-only assignment."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import connect
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


def _insert(identity_id, type_, name, detail):
    conn = connect()
    conn.execute(
        "INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (identity_id, type_, name, "test", "2026-01-01", "2026-11-01",
         "medium", "orphan", None, None, json.dumps(detail)))
    conn.commit()
    conn.close()


def _suggest(identity_id):
    return client.post(f"/identities/{identity_id}/suggest-owner").json()


def test_rule1_san_app_map():
    # legacy-billing orphan cert: SAN names the billing app -> Payments
    s = _suggest("nhi-008")["suggestion"]
    assert s["rule"] == "san_app_map"
    assert s["owner_id"] == "own-01" and s["team"] == "Payments"
    assert s["confidence"] == 92 and s["evidence"]


def test_rule2_tags():
    _insert("test-tags", "api_key", "key-mystery", {"tags": {"team": "risk"}})
    s = _suggest("test-tags")["suggestion"]
    assert s["rule"] == "tags" and s["owner_id"] == "own-06"
    assert s["confidence"] == 88


def test_rule3_codeowners():
    _insert("test-co", "mcp_server", "mcp-payments-refunds", {"tools": []})
    s = _suggest("test-co")["suggestion"]
    assert s["rule"] == "codeowners" and s["owner_id"] == "own-01"
    assert s["confidence"] == 82


def test_rule4_naming_convention():
    # svc-support-exports: no tags, no CODEOWNERS pattern -> svc-<team>-*
    s = _suggest("nhi-026")["suggestion"]
    assert s["rule"] == "naming" and s["owner_id"] == "own-08"
    assert s["confidence"] == 75


def test_rule5_trail():
    _insert("test-trail", "agent", "agent-mystery-x",
            {"human_owner_team": "data", "tools": []})
    s = _suggest("test-trail")["suggestion"]
    assert s["rule"] == "trail" and s["owner_id"] == "own-04"
    assert s["confidence"] == 60


def test_no_rule_matches_returns_none():
    # mcp-orphan-4: critical and scary, but no evidence of an owner
    body = _suggest("nhi-060")
    assert body["suggestion"] is None


def test_suggest_never_assigns():
    conn = connect()
    before = conn.execute("SELECT COUNT(*) FROM assignment").fetchone()[0]
    conn.close()
    _suggest("nhi-008")
    ident = client.get("/identities/nhi-008").json()
    assert ident["status"] == "orphan" and ident["owner_id"] is None
    conn = connect()
    after = conn.execute("SELECT COUNT(*) FROM assignment").fetchone()[0]
    conn.close()
    assert after == before


def test_assign_requires_approver():
    missing = client.post("/identities/nhi-008/assign",
                          json={"owner_id": "own-01"})
    assert missing.status_code == 422
    blank = client.post("/identities/nhi-008/assign",
                        json={"owner_id": "own-01", "approved_by": "  "})
    assert blank.status_code == 422
    assert client.get("/identities/nhi-008").json()["status"] == "orphan"


def test_assign_sets_owner_with_evidence_and_audit():
    r = client.post("/identities/nhi-008/assign",
                    json={"owner_id": "own-01", "approved_by": "sairamreddy"})
    assert r.status_code == 200
    body = r.json()
    assert body["method"] == "human" and body["approved_by"] == "sairamreddy"
    assert body["confidence"] == 92  # approved the rule's suggestion
    assert body["evidence"]

    ident = client.get("/identities/nhi-008").json()
    assert ident["status"] == "owned" and ident["owner"]["name"] == "Priya Nair"

    conn = connect()
    audit = conn.execute(
        "SELECT * FROM audit_log WHERE action='assign_owner'"
        " AND identity_id='nhi-008'").fetchall()
    conn.close()
    assert len(audit) == 1 and "sairamreddy" in audit[0]["detail"]


def test_assign_unknown_owner_or_identity_404():
    r = client.post("/identities/nhi-008/assign",
                    json={"owner_id": "own-99", "approved_by": "x"})
    assert r.status_code == 404
    r = client.post("/identities/nhi-999/assign",
                    json={"owner_id": "own-01", "approved_by": "x"})
    assert r.status_code == 404
