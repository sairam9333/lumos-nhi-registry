"""Session 7 checks: fingerprinting + provenance for a self-signed orphan.

No public internet: the test generates its own self-signed cert named
like a work server (wnapp...), serves it on 127.0.0.1 behind a real
HTTPS server that answers GET / with a Server header and a page title,
and fingerprints that.
"""
import http.server
import socket
import ssl
import threading
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from app.discovery.fingerprint import (
    is_self_signed,
    looks_like_server_name,
    port_fingerprint,
)
from app.main import app
from app import seed as seed_module

client = TestClient(app)


def reseed_fixture():
    seed_module.load()


class _Handler(http.server.BaseHTTPRequestHandler):
    server_version = "TestApp/1.0"

    def do_GET(self):
        body = b"<html><head><title>Billing Portal</title></head><body>ok</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def _make_cert_files(tmp: str):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(
        NameOID.COMMON_NAME, "wnapp1234.internal.example.com")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(0x2000)
            .not_valid_before(now - timedelta(days=30))
            .not_valid_after(now + timedelta(days=335))
            .sign(key, hashes.SHA256()))
    cert_path, key_path = f"{tmp}/cert.pem", f"{tmp}/key.pem"
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,
                                  serialization.PrivateFormat.TraditionalOpenSSL,
                                  serialization.NoEncryption()))
    return cert_path, key_path


class _HTTPSServer(threading.Thread):
    def __init__(self, cert_path, key_path):
        super().__init__(daemon=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert_path, key_path)
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.socket = ctx.wrap_socket(self.httpd.socket, server_side=True)
        self.port = self.httpd.server_address[1]

    def run(self):
        self.httpd.serve_forever(poll_interval=0.1)

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def test_port_fingerprints():
    assert "Tomcat" in port_fingerprint(8443)["likely_service"]
    assert "WinRM" in port_fingerprint(5986)["likely_service"]
    assert "WebSphere" in port_fingerprint(9443)["likely_service"]
    assert port_fingerprint(49999)["likely_service"] == "unknown service"


def test_server_name_hint_and_self_signed():
    assert looks_like_server_name("wnapp1234.internal.example.com") is True
    assert looks_like_server_name("payments-api.example.com") is False
    cert = {"subject": "CN=wnapp1234", "issuer": "CN=wnapp1234"}
    assert is_self_signed(cert) is True
    assert is_self_signed({"subject": "CN=a", "issuer": "CN=CA"}) is False


def test_fingerprint_endpoint_and_provenance(tmp_path):
    reseed_fixture()
    server = _HTTPSServer(*_make_cert_files(str(tmp_path)))
    server.start()
    try:
        target = f"127.0.0.1:{server.port}"
        r = client.post("/discovery/fingerprint", json={"hosts": [target, "127.0.0.1:1"]})
        assert r.status_code == 200
        body = r.json()
        assert body["scanned"] == 1 and body["errors"] == 1
        ok = body["results"][0]
        assert ok["ok"] is True
        fp = ok["fingerprint"]
        # Self-signed: issuer == subject on the served cert.
        assert fp["is_self_signed"] is True
        # The cert is named after its server, not an app.
        assert fp["server_name_hint"] is True
        assert fp["cert_name"] == "wnapp1234.internal.example.com"
        # The service introduced itself over HTTPS.
        probe = fp["service_probe"]
        assert probe["ok"] is True
        assert probe["status"] == 200
        assert probe["title"] == "Billing Portal"
        assert "TestApp" in (probe["server_header"] or "")

        # The fingerprint was stored on the identity row.
        ident = client.get(f"/identities/{ok['identity_id']}").json()
        assert ident["status"] == "orphan" and ident["owner_id"] is None
        assert ident["detail"]["fingerprint"]["is_self_signed"] is True

        # Provenance: self-signed verdict, server anchor, attestation —
        # and no owner invented anywhere.
        prov = client.get(f"/identities/{ok['identity_id']}/provenance").json()
        assert prov["is_self_signed"] is True
        assert "self-signed" in prov["verdict"]
        assert prov["accountable_owner"] is None
        steps = [s["step"] for s in prov["chain"]]
        assert steps == ["certificate", "port_fingerprint",
                         "server_anchor", "attestation"]
        anchor = prov["chain"][2]["finding"]
        assert "No CA record" in anchor and "CMDB" in anchor
        attestation = prov["chain"][3]["finding"]
        assert "replace with a managed certificate" in attestation
        assert "retire the certificate" in attestation
        assert "accept the risk" in attestation
    finally:
        server.stop()


def test_provenance_before_fingerprint_says_so(tmp_path):
    reseed_fixture()
    # unknown-host-10-4-22-18: the seeded IP-only orphan, never fingerprinted.
    row = client.get("/identities?status=orphan").json()
    ident = next(i for i in row if "unknown-host" in i["name"])
    prov = client.get(f"/identities/{ident['id']}/provenance").json()
    assert prov["accountable_owner"] is None
    assert any("Not fingerprinted yet" in s["finding"]
               for s in prov["chain"])
    assert any(s["step"] == "attestation" for s in prov["chain"])
