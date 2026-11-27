"""Session 2 checks: the TLS scanner against a LOCAL self-signed server.

No public internet: the test generates its own cert, serves it on
127.0.0.1 with a real TLS handshake, and scans that.
"""
import socket
import ssl
import threading
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from app.discovery import fetch_certificate, parse_target
from app.main import app
from app import seed as seed_module

client = TestClient(app)


@pytest.fixture(autouse=True)
def reseed():
    seed_module.load()


def _make_cert_files(tmp: str):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test.local")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(0x1000)
            .not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName(
                [x509.DNSName("test.local"),
                 x509.IPAddress(__import__("ipaddress").IPv4Address("127.0.0.1"))]),
                critical=False)
            .sign(key, hashes.SHA256()))
    cert_path, key_path = f"{tmp}/cert.pem", f"{tmp}/key.pem"
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,
                                  serialization.PrivateFormat.TraditionalOpenSSL,
                                  serialization.NoEncryption()))
    return cert_path, key_path


class _TLSServer(threading.Thread):
    def __init__(self, cert_path, key_path):
        super().__init__(daemon=True)
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(cert_path, key_path)
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.sock.settimeout(0.5)
        self.port = self.sock.getsockname()[1]
        self._stop = False

    def run(self):
        while not self._stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break  # socket closed by stop() while accept() was blocked
            try:
                tls = self.ctx.wrap_socket(conn, server_side=True)
                tls.close()
            except ssl.SSLError:
                pass

    def stop(self):
        self._stop = True
        self.sock.close()


@pytest.fixture(scope="module")
def tls_server(tmp_path_factory):
    tmp = str(tmp_path_factory.mktemp("tls"))
    server = _TLSServer(*_make_cert_files(tmp))
    server.start()
    yield server
    server.stop()


def test_parse_target():
    assert parse_target("example.com") == ("example.com", 443)
    assert parse_target("example.com:8443") == ("example.com", 8443)
    assert parse_target({"host": "h", "port": 9443}) == ("h", 9443)


def test_fetch_certificate_fields(tls_server):
    cert = fetch_certificate("127.0.0.1", tls_server.port)
    assert cert["cn"] == "test.local"
    assert "test.local" in cert["sans"]
    assert "127.0.0.1" in cert["sans"]
    assert cert["serial"] == "1000"
    assert cert["issuer_cn"] == "test.local"  # self-signed: issuer == subject
    assert cert["days_to_expiry"] in (364, 365)


def test_scan_endpoint_stores_orphan_and_survives_bad_host(tls_server):
    target = f"127.0.0.1:{tls_server.port}"
    r = client.post("/discovery/scan-certs",
                    json={"hosts": [target, "127.0.0.1:1"]})
    assert r.status_code == 200
    body = r.json()
    assert body["scanned"] == 1 and body["errors"] == 1
    ok, bad = body["results"]
    assert ok["ok"] is True and ok["cn"] == "test.local"
    assert bad["ok"] is False and bad["error"]  # per-host error, batch lived

    ident = client.get(f"/identities/{ok['identity_id']}").json()
    assert ident["type"] == "certificate"
    assert ident["status"] == "orphan" and ident["owner_id"] is None
    assert "test.local" in ident["detail"]["san"]
    assert ident["expires_at"] == ok["not_after"]

    # rescan: same identity id, no duplicate row
    again = client.post("/discovery/scan-certs", json={"hosts": [target]})
    assert again.json()["results"][0]["identity_id"] == ok["identity_id"]
    assert client.get("/stats").json()["total"] == 61
