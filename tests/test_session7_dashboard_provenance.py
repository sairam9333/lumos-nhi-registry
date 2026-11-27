"""Session 7 UI checks: the dashboard provenance page.

The page must render the same build_provenance() chain the JSON API
returns — and for the IP-only orphan nhi-012 (unknown-host-10-4-22-18)
it must claim NO owner, because no record backs one.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import seed as seed_module

client = TestClient(app)

STEP_NAMES = ["certificate", "port_fingerprint",
              "issuance_records", "attestation"]


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


def test_provenance_page_ip_only_orphan_claims_no_owner():
    r = client.get("/dashboard/provenance/nhi-012")
    assert r.status_code == 200
    text = r.text
    assert "unknown-host-10-4-22-18" in text
    for step in STEP_NAMES:  # all four chain steps, in the page
        assert step in text
    # The page says plainly that no owner is proven, and names nobody.
    assert "No accountable owner is proven" in text
    assert "Priya Nair" not in text
    assert "open — next action" in text  # attestation shown as the next step
    # The API agrees: no owner was invented for this identity.
    prov = client.get("/identities/nhi-012/provenance").json()
    assert prov["accountable_owner"] is None
    assert [s["step"] for s in prov["chain"]] == STEP_NAMES


def test_provenance_page_owned_ca_issued_cert_renders_chain():
    r = client.get("/dashboard/provenance/nhi-001")  # payments-api, own-01
    assert r.status_code == 200
    text = r.text
    assert "payments-api.internal.example.com" in text
    for step in STEP_NAMES:
        assert step in text
    assert "Issuance records" in text  # CA-issued path, not server anchor


def test_provenance_page_unknown_identity_is_404():
    assert client.get("/dashboard/provenance/nhi-999").status_code == 404
    assert client.get("/dashboard/provenance/nope").status_code == 404


def test_home_orphan_queue_links_to_provenance():
    text = client.get("/").text
    assert 'href="/dashboard/provenance/nhi-012"' in text
    # and the review page links its certificates too
    review = client.get("/dashboard/review/own-01").text
    assert 'href="/dashboard/provenance/nhi-001"' in review
