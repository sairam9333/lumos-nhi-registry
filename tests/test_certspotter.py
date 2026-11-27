"""Session 6 checks: CertSpotter / Certificate Transparency import.

No live network: the HTTP layer is faked at two levels — fetch_issuances
is replaced with canned issuances shaped exactly like the real
api.certspotter.com response for github.com, and httpx.Client itself is
faked once to prove upstream errors become CertSpotterError, not crashes.
"""
import pytest
from fastapi.testclient import TestClient

import app.discovery.certspotter as cs
from app.main import app
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


# Canned issuances, field-for-field the real CertSpotter shape.
ISSUANCES = [
    {
        "id": "16878377385",
        "cert_sha256": "06e6a4a004329905d4a4e7c0d2c6ec7a632c56443f25642"
                       "4a43cc786951b3149",
        "dns_names": ["*.github.com", "github.com"],
        "issuer": {"friendly_name": "Sectigo",
                   "name": "C=GB, O=Sectigo Limited, CN=Sectigo Public "
                           "Server Authentication CA DV E36"},
        "not_before": "2026-08-30T00:00:00Z",
        "not_after": "2026-11-27T23:59:59Z",
        "revoked": False,
    },
    {
        "id": "17510115980",
        "cert_sha256": "f2f9a159ce50a0a168b3eaeaf2fced5addd49ba38e2bf63248"
                       "f057a139fc7856",
        "dns_names": ["*.github.com", "*.github.io",
                      "*.githubusercontent.com", "github.com",
                      "github.io", "githubusercontent.com"],
        "issuer": {"friendly_name": "Let's Encrypt",
                   "name": "C=US, O=Let's Encrypt, CN=YR1"},
        "not_before": "2026-09-30T23:44:46Z",
        "not_after": "2026-12-29T23:44:45Z",
        "revoked": False,
    },
    {
        "id": "17770502620",
        "cert_sha256": "d0047fd64e27c628fdf51599b5495d13943770595ad4b8ce457"
                       "30bb9e9ea3ef7",
        "dns_names": ["garage.github.com", "gist.github.com",
                      "github.com", "www.github.com"],
        "issuer": {"friendly_name": "Sectigo",
                   "name": "C=GB, O=Sectigo Limited, CN=Sectigo Public "
                           "Server Authentication CA DV R36"},
        "not_before": "2026-10-14T00:00:00Z",
        "not_after": "2027-01-11T23:59:59Z",
        "revoked": True,
    },
]

FIRST_ID = "ct-" + ISSUANCES[0]["cert_sha256"][:12]


def _fake_fetch(issuances):
    return lambda domain: issuances


@pytest.fixture()
def fake_api(monkeypatch):
    monkeypatch.setattr(cs, "fetch_issuances", _fake_fetch(ISSUANCES))


def test_import_maps_real_fields(fake_api):
    r = client.post("/discovery/import/certspotter",
                    json={"domain": "github.com"})
    assert r.status_code == 200
    body = r.json()
    assert body["error"] is None
    assert body["imported"] == 3 and body["updated"] == 0
    assert body["total"] == 3

    stats = client.get("/stats").json()
    assert stats["total"] == 63 and stats["orphans"] == 27

    ident = client.get(f"/identities/{FIRST_ID}").json()
    assert ident["type"] == "certificate"
    assert ident["status"] == "orphan" and ident["owner_id"] is None
    assert ident["name"] == "*.github.com"  # first dns_name
    assert ident["source"] == "certspotter"
    assert ident["expires_at"] == "2026-11-27"
    d = ident["detail"]
    assert d["source"] == "certspotter"
    assert d["issuer"] == "Sectigo"  # friendly_name wins
    assert d["dns_names"] == ["*.github.com", "github.com"]
    assert d["cert_sha256"] == ISSUANCES[0]["cert_sha256"]
    assert d["revoked"] is False

    revoked = client.get(
        "/identities/ct-" + ISSUANCES[2]["cert_sha256"][:12]).json()
    assert revoked["detail"]["revoked"] is True
    assert revoked["detail"]["issuer_name"].endswith("CA DV R36")


def test_reimport_updates_never_duplicates(fake_api):
    client.post("/discovery/import/certspotter", json={"domain": "github.com"})
    again = client.post("/discovery/import/certspotter",
                        json={"domain": "github.com"}).json()
    assert again["imported"] == 0 and again["updated"] == 3
    assert client.get("/stats").json()["total"] == 63


def test_reimport_preserves_assigned_owner(monkeypatch):
    monkeypatch.setattr(cs, "fetch_issuances", _fake_fetch(ISSUANCES))
    client.post("/discovery/import/certspotter", json={"domain": "github.com"})
    r = client.post(f"/identities/{FIRST_ID}/assign",
                    json={"owner_id": "own-03", "approved_by": "sairamreddy"})
    assert r.status_code == 200

    # upstream now reports a renewed cert (same sha, later expiry)
    renewed = [dict(ISSUANCES[0], not_after="2027-02-25T23:59:59Z")]
    monkeypatch.setattr(cs, "fetch_issuances", _fake_fetch(renewed))
    out = client.post("/discovery/import/certspotter",
                      json={"domain": "github.com"}).json()
    assert out["updated"] == 1

    ident = client.get(f"/identities/{FIRST_ID}").json()
    assert ident["status"] == "owned" and ident["owner_id"] == "own-03"
    assert ident["expires_at"] == "2027-02-25"  # refreshed, owner intact


def test_upstream_error_is_data_not_a_crash(monkeypatch):
    def boom(domain):
        raise cs.CertSpotterError("CertSpotter returned HTTP 502 for x.com")
    monkeypatch.setattr(cs, "fetch_issuances", boom)
    r = client.post("/discovery/import/certspotter",
                    json={"domain": "github.com"})
    assert r.status_code == 200
    body = r.json()
    assert body["imported"] == 0 and "502" in body["error"]
    assert client.get("/stats").json()["total"] == 60  # nothing stored


def test_bad_domain_and_empty_result():
    bad = client.post("/discovery/import/certspotter",
                      json={"domain": "not a domain!!"})
    assert bad.status_code == 200
    assert "invalid domain" in bad.json()["error"]

    out = cs.import_domain("example.com", fetcher=lambda d: [])
    assert out["imported"] == 0 and "no certificates" in out["error"]


class _FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class _FakeClient:
    response = None

    def __init__(self, *a, **kw):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, params=None):
        return self.response


def test_fetch_issuances_upstream_non200(monkeypatch):
    _FakeClient.response = _FakeResponse(502)
    monkeypatch.setattr(cs.httpx, "Client", _FakeClient)
    with pytest.raises(cs.CertSpotterError, match="502"):
        cs.fetch_issuances("github.com")


def test_fetch_issuances_parses_json_list(monkeypatch):
    _FakeClient.response = _FakeResponse(200, ISSUANCES)
    monkeypatch.setattr(cs.httpx, "Client", _FakeClient)
    assert cs.fetch_issuances("github.com") == ISSUANCES
    _FakeClient.response = _FakeResponse(200, {"not": "a list"})
    with pytest.raises(cs.CertSpotterError, match="unexpected"):
        cs.fetch_issuances("github.com")


def test_dashboard_import_form_tag_and_notice(fake_api):
    home = client.get("/")
    assert home.status_code == 200
    assert "Import real certificates" in home.text
    assert "/dashboard/import-certspotter" in home.text

    r = client.post("/dashboard/import-certspotter",
                    data={"domain": "github.com"}, follow_redirects=False)
    assert r.status_code == 303
    assert "3%20new" in r.headers["location"]  # notice carries the count

    page = client.get(r.headers["location"])
    assert page.status_code == 200
    assert "Imported real certificates for github.com" in page.text
    assert "via Certificate Transparency" in page.text  # orphan-queue tag
    assert "*.github.com" in page.text
