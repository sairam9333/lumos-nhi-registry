"""Session 5 checks: dashboard pages + approve/reject form flows."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import connect
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


def test_home_shows_stats_queue_suggestions_and_flags():
    r = client.get("/")
    assert r.status_code == 200
    text = r.text
    assert "NHI Registry" in text
    assert "legacy-billing.internal.example.com" in text  # orphan queue
    assert "mcp-orphan-4" in text
    assert "Priya Nair" in text          # the suggestion for legacy-billing
    assert "confidence 92/100" in text
    assert "cert-expires-in-12d" in text  # risk flags rendered
    assert "orphan-for-" in text


def test_dashboard_approve_flow_assigns_owner():
    r = client.post("/dashboard/assign",
                    data={"identity_id": "nhi-008", "owner_id": "own-01",
                          "approved_by": "sairamreddy"},
                    follow_redirects=False)
    assert r.status_code == 303
    ident = client.get("/identities/nhi-008").json()
    assert ident["status"] == "owned" and ident["owner_id"] == "own-01"


def test_dashboard_reject_records_audit_and_assigns_nothing():
    r = client.post("/dashboard/reject",
                    data={"identity_id": "nhi-026", "owner_id": "own-08",
                          "rejected_by": "sairamreddy"},
                    follow_redirects=False)
    assert r.status_code == 303
    assert client.get("/identities/nhi-026").json()["status"] == "orphan"
    conn = connect()
    rows = conn.execute(
        "SELECT * FROM audit_log WHERE action='reject_suggestion'"
        " AND identity_id='nhi-026'").fetchall()
    conn.close()
    assert len(rows) == 1 and "sairamreddy" in rows[0]["detail"]


def test_owner_review_page():
    r = client.get("/dashboard/review/own-01")
    assert r.status_code == 200
    assert "Priya Nair" in r.text
    assert "payments-api.internal.example.com" in r.text
    assert client.get("/dashboard/review/own-99").status_code == 404
