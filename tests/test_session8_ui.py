"""Session 8 checks: the JSON reject endpoint the React UI needs
(mirrors the dashboard's audit-only reject) and the /ui static mount
for the built Bolt frontend."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import connect
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


def _audit_rows(identity_id: str, action: str) -> list:
    conn = connect()
    rows = conn.execute(
        "SELECT * FROM audit_log WHERE identity_id = ? AND action = ?",
        (identity_id, action)).fetchall()
    conn.close()
    return rows


def test_reject_records_audit_and_assigns_nothing():
    # nhi-008 = legacy-billing, whose suggestion is own-01 (Priya Nair).
    r = client.post("/identities/nhi-008/reject",
                    json={"owner_id": "own-01", "rejected_by": "sairamreddy"})
    assert r.status_code == 200
    body = r.json()
    assert body["action"] == "reject_suggestion"
    assert body["proposed_owner"] == "own-01"
    assert body["rejected_by"] == "sairamreddy"

    ident = client.get("/identities/nhi-008").json()
    assert ident["status"] == "orphan" and ident["owner_id"] is None
    assert "assignment" not in ident

    rows = _audit_rows("nhi-008", "reject_suggestion")
    assert len(rows) == 1
    assert "rejected_by=sairamreddy" in rows[0]["detail"]
    assert "proposed_owner=own-01" in rows[0]["detail"]


def test_reject_requires_a_human_name():
    r = client.post("/identities/nhi-008/reject",
                    json={"owner_id": "own-01", "rejected_by": "   "})
    assert r.status_code == 422
    r = client.post("/identities/nhi-008/reject",
                    json={"owner_id": "own-01"})
    assert r.status_code == 422
    assert _audit_rows("nhi-008", "reject_suggestion") == []


def test_reject_unknown_identity_is_404():
    r = client.post("/identities/nhi-999/reject",
                    json={"owner_id": "own-01", "rejected_by": "sairamreddy"})
    assert r.status_code == 404


def test_reject_without_proposed_owner_still_records():
    r = client.post("/identities/nhi-009/reject",
                    json={"rejected_by": "sairamreddy"})
    assert r.status_code == 200
    assert r.json()["proposed_owner"] is None
    assert len(_audit_rows("nhi-009", "reject_suggestion")) == 1


def test_ui_mount_serves_built_spa_and_old_dashboard_survives():
    r = client.get("/ui")
    assert r.status_code == 200
    assert '<div id="root">' in r.text
    assert "/ui/assets/" in r.text  # built bundle, referenced under /ui

    r = client.get("/ui/")
    assert r.status_code == 200
    assert '<div id="root">' in r.text

    # The server-rendered dashboard is untouched by the mount.
    r = client.get("/")
    assert r.status_code == 200
    assert "legacy-billing.internal.example.com" in r.text
    assert client.get("/health").json()["version"] == "0.10.0"
