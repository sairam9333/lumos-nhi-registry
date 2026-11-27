"""Session 2 — real TLS certificate scanner.

This is the discovery edge the seed data only pretended to have: given a
host:port, open a real TLS connection, read the X.509 certificate the
server presents, and turn it into an identity row of type ``certificate``.

Design points worth defending:

- **We read the cert even when we don't trust it.** The TLS context uses
  ``CERT_NONE`` on purpose: a discovery tool that refuses self-signed or
  expired certs would miss exactly the orphaned, forgotten certs it
  exists to find. Verification is a separate question from inventory.
- **Parsing is real X.509 parsing** (the ``cryptography`` library) on the
  DER bytes from the handshake — subject, SANs, issuer, serial, validity
  window — not string scraping.
- **A bad host never kills the batch.** Every host is scanned in its own
  try/except and comes back as either a cert result or a per-host error.
- **Rescans update, never duplicate, and never steal an owner.** The
  identity id is derived from host:port, and an existing row keeps its
  status/owner — scanning a cert you already assigned must not reset it
  back to orphan.
"""
from __future__ import annotations

import json
import re
import socket
import sqlite3
import ssl
from datetime import datetime, timezone

from cryptography import x509
from cryptography.x509.oid import ExtensionOID, NameOID

from app.models import connect

DEFAULT_PORT = 443
DEFAULT_TIMEOUT = 5.0


def parse_target(entry) -> tuple[str, int]:
    """Accept 'host', 'host:port', or {'host': ..., 'port': ...}."""
    if isinstance(entry, dict):
        return str(entry["host"]), int(entry.get("port", DEFAULT_PORT))
    text = str(entry).strip()
    if ":" in text:
        host, _, port = text.rpartition(":")
        return host, int(port)
    return text, DEFAULT_PORT


def _name_cn(name: x509.Name) -> str | None:
    attrs = name.get_attributes_for_oid(NameOID.COMMON_NAME)
    return attrs[0].value if attrs else None


def fetch_certificate(host: str, port: int = DEFAULT_PORT,
                      timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Connect to host:port over TLS and return the parsed cert fields.

    Raises OSError / ssl.SSLError / socket.timeout on any connection or
    handshake failure — callers that scan in batches should use
    scan_host(), which converts failures into per-host error dicts.
    """
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE  # discovery reads untrusted certs too
    with socket.create_connection((host, port), timeout=timeout) as raw:
        with context.wrap_socket(raw, server_hostname=host) as tls:
            der = tls.getpeercert(binary_form=True)
    cert = x509.load_der_x509_certificate(der)

    sans: list[str] = []
    try:
        san_ext = cert.extensions.get_extension_for_oid(
            ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value
        sans = (san_ext.get_values_for_type(x509.DNSName)
                + [str(ip) for ip in
                   san_ext.get_values_for_type(x509.IPAddress)])
    except x509.ExtensionNotFound:
        pass

    not_before = cert.not_valid_before_utc
    not_after = cert.not_valid_after_utc
    today = datetime.now(timezone.utc).date()
    return {
        "host": host,
        "port": port,
        "subject": cert.subject.rfc4514_string(),
        "cn": _name_cn(cert.subject),
        "sans": sans,
        "issuer": cert.issuer.rfc4514_string(),
        "issuer_cn": _name_cn(cert.issuer),
        "serial": format(cert.serial_number, "x"),
        "not_before": not_before.date().isoformat(),
        "not_after": not_after.date().isoformat(),
        "days_to_expiry": (not_after.date() - today).days,
    }


def _identity_id(host: str, port: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", host.lower()).strip("-")
    return f"cert-{slug}-{port}"


def store_certificate(conn: sqlite3.Connection, cert: dict) -> str:
    """Create the identity row for a scanned cert, or refresh an existing
    one. New rows start as orphans; existing rows keep owner and status."""
    identity_id = _identity_id(cert["host"], cert["port"])
    detail = {
        "cn": cert["cn"] or cert["host"],
        "san": cert["sans"],
        "issuer": cert["issuer_cn"] or cert["issuer"],
        "serial": cert["serial"],
        "host": cert["host"],
        "port": cert["port"],
        "not_before": cert["not_before"],
        "not_after": cert["not_after"],
        "days_to_expiry": cert["days_to_expiry"],
    }
    existing = conn.execute("SELECT id FROM identity WHERE id = ?",
                            (identity_id,)).fetchone()
    if existing:
        conn.execute(
            "UPDATE identity SET expires_at = ?, detail = ? WHERE id = ?",
            (cert["not_after"], json.dumps(detail), identity_id))
    else:
        conn.execute(
            "INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (identity_id, "certificate", cert["host"], "tls-scan",
             cert["not_before"], None, "medium", "orphan", None,
             cert["not_after"], json.dumps(detail)))
    conn.commit()
    return identity_id


def scan_host(entry, conn: sqlite3.Connection | None = None) -> dict:
    """Scan one target; never raises. Returns a result dict with either
    the cert fields + identity_id, or {'ok': False, 'error': ...}."""
    try:
        host, port = parse_target(entry)
    except Exception as exc:  # malformed target string/dict
        return {"target": str(entry), "ok": False,
                "error": f"bad target: {exc}"}
    try:
        cert = fetch_certificate(host, port)
    except Exception as exc:  # unreachable host, TLS failure, timeout...
        return {"host": host, "port": port, "ok": False,
                "error": f"{type(exc).__name__}: {exc}"}
    own_conn = conn is None
    if own_conn:
        conn = connect()
    try:
        identity_id = store_certificate(conn, cert)
    finally:
        if own_conn:
            conn.close()
    return {"ok": True, "identity_id": identity_id, **cert}


def scan_and_store(hosts: list, conn: sqlite3.Connection | None = None) -> dict:
    """Scan a batch of targets into the registry. One result per target,
    in order; failures are per-host errors, not batch failures."""
    own_conn = conn is None
    if own_conn:
        conn = connect()
    try:
        results = [scan_host(h, conn) for h in hosts]
    finally:
        if own_conn:
            conn.close()
    return {
        "results": results,
        "scanned": sum(1 for r in results if r["ok"]),
        "errors": sum(1 for r in results if not r["ok"]),
    }
