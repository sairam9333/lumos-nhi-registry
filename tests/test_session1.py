"""Session 1 checks: seed counts, orphan queue, stats, review page."""
from fastapi.testclient import TestClient

from app.main import app
from app import seed as seed_module

client = TestClient(app)


def setup_module():
    seed_module.load()


def test_seed_counts():
    counts = seed_module.load()
    assert counts == {"identities": 60, "orphans": 24, "owners": 8}


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_stats():
    s = client.get("/stats").json()
    assert s["total"] == 60 and s["orphans"] == 24
    assert s["by_type"] == {"certificate": 15, "service_account": 12,
                            "api_key": 12, "agent": 11, "mcp_server": 10}


def test_orphan_queue():
    orphans = client.get("/identities?status=orphan").json()
    assert len(orphans) == 24
    assert all(i["status"] == "orphan" and i["owner_id"] is None for i in orphans)
    # the demo story: an expiring orphan cert and a critical orphan MCP server
    names = {i["name"] for i in orphans}
    assert "legacy-billing.internal.example.com" in names
    assert "mcp-orphan-4" in names
    legacy = next(i for i in orphans if i["name"].startswith("legacy-billing"))
    assert "cert-expires-in-12d" in legacy["risk_flags"]
    assert "orphan-high-privilege" in legacy["risk_flags"]


def test_owned_identity_has_evidence():
    ident = client.get("/identities/nhi-001").json()
    assert ident["status"] == "owned"
    assert ident["assignment"]["confidence"] == 92
    assert ident["assignment"]["evidence"], "owner must be provable, not asserted"
    assert ident["owner"]["team"] == "Payments"


def test_owner_review():
    review = client.get("/owners/own-01/review").json()
    assert review["owner"]["name"] == "Priya Nair"
    assert review["count"] == len(review["identities"]) > 0
    assert all(i["owner_id"] == "own-01" for i in review["identities"])
