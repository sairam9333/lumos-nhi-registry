"""Session 7 — fingerprinting layer for the TLS scanner.

The discovery problem from sairamreddy's real work: Qualys hands over
an IP and a strange cert name (a server name like WNAPP..., no SAN, no
proper common name), and most of those certs are self-signed, so there
is no CA, no CSR, no central issuance record to trace. The question
"which app uses this file, and where is the file?" cannot be answered
from the certificate alone.

What this layer adds, all from the outside, with no server login:

- **Self-signed detection.** Issuer == subject means the cert signed
  itself on the server. No CA record exists — stop looking for one.
- **Port fingerprint.** Ports have habits: 5986 is WinRM, 8443 is
  usually Tomcat/Java, 9443 smells like WebSphere, 7002 is WebLogic.
  The port names the *species* of listener before anything else.
- **Service probing.** A plain HTTPS GET / lets the service introduce
  itself: the ``Server:`` header, a redirect to a real hostname, the
  page title. A redirect is gold — it often reveals the app's true
  DNS name.
- **Server-name hint.** A WNA/WNAPP-style name is a Windows server
  hostname, not an app name. The cert has no CMDB record — but the
  *server* does. That is the anchor for the provenance chain.

Nothing here invents an owner. Fingerprinting only gathers evidence;
``app/ownership/provenance.py`` assembles it into a proof chain, and
the last step is always a question for the server's support group.
"""
from __future__ import annotations

import http.client
import json
import re
import sqlite3
import ssl

from app.discovery.scanner import scan_host

# Port -> (likely service, why it matters). Guesses, labelled as such:
# a fingerprint narrows the hunt, it never proves the app.
PORT_FINGERPRINTS = {
    443: ("https (generic)", "could be anything — probe the service next"),
    80: ("http (generic)", "plain HTTP — probe the service next"),
    8443: ("Tomcat / Java app server", "8443 is the usual Java/Tomcat TLS port"),
    9443: ("WebSphere / Java app server", "9443 smells like WebSphere"),
    7002: ("WebLogic", "7002 is the usual WebLogic TLS port"),
    8080: ("http-alt / app server", "common alt-HTTP port for Java apps"),
    8000: ("http-alt / app server", "common alt-HTTP port"),
    5986: ("WinRM (Windows management)", "5986 is WinRM over HTTPS"),
    3389: ("RDP (Windows desktop)", "3389 is Remote Desktop, not TLS"),
    636: ("LDAPS (directory)", "636 is LDAP over TLS"),
    3269: ("Global Catalog LDAPS", "3269 is the AD global catalog over TLS"),
    5432: ("PostgreSQL", "5432 is the Postgres port"),
    3306: ("MySQL", "3306 is the MySQL port"),
    6379: ("Redis", "6379 is the Redis port"),
    27017: ("MongoDB", "27017 is the MongoDB port"),
}

_SERVER_NAME_RE = re.compile(r"^(wn|wna|wnapp|ln|up)[a-z0-9-]*$", re.IGNORECASE)


def is_self_signed(cert: dict) -> bool:
    """True when issuer == subject: the cert signed itself, on the box.

    A self-signed cert has no CA, no CSR and no central record. The
    proof chain must anchor on the server instead (see provenance).
    """
    return bool(cert.get("subject")) and cert.get("subject") == cert.get("issuer")


def looks_like_server_name(name: str | None) -> bool:
    """True when the name looks like a server hostname, not an app name.

    WNAPP... / WNA... / LNAP... / UP... are NT-style server hostnames.
    A cert named after its server tells you the machine, not the app.
    """
    if not name:
        return False
    first = name.split(".")[0]
    return bool(_SERVER_NAME_RE.match(first)) or first.lower().startswith("wn")


def port_fingerprint(port: int) -> dict:
    service, hint = PORT_FINGERPRINTS.get(
        port, ("unknown service", f"port {port} has no known fingerprint"))
    return {"port": port, "likely_service": service, "hint": hint}


def probe_service(host: str, port: int, timeout: float = 5.0) -> dict:
    """GET / over TLS and let the service introduce itself.

    Never raises: a service that does not speak HTTP (WinRM, RDP, a
    database) just comes back as an error, which is itself evidence.
    Captures status, Server header, redirect Location, and page title.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # discovery reads untrusted certs too
    try:
        conn = http.client.HTTPSConnection(
            host, port, timeout=timeout, context=ctx)
        conn.request("GET", "/", headers={"User-Agent": "nhi-registry/0.7"})
        resp = conn.getresponse()
        body = resp.read(8192).decode("utf-8", errors="ignore")
        conn.close()
    except Exception as exc:  # not HTTP, unreachable, TLS failure...
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    title = None
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()[:120] or None
    return {
        "ok": True,
        "status": resp.status,
        "server_header": resp.getheader("Server"),
        "redirect_to": resp.getheader("Location"),
        "title": title,
    }


def fingerprint_host(entry, conn: sqlite3.Connection | None = None) -> dict:
    """Scan one target, probe its service, store the fingerprint on the
    identity row. Never raises; a dead host is a per-host error."""
    result = scan_host(entry, conn)
    if not result.get("ok"):
        return result
    host, port = result["host"], result["port"]
    fingerprint = {
        "is_self_signed": is_self_signed(result),
        "port": port_fingerprint(port),
        "service_probe": probe_service(host, port),
        "server_name_hint": looks_like_server_name(result.get("cn") or host),
        "cert_name": result.get("cn"),
    }
    # Merge the fingerprint into the stored identity detail, keeping
    # owner/status untouched (a rescan must never un-assign a cert).
    own_conn = conn is None
    if own_conn:
        from app.models import connect
        conn = connect()
    try:
        row = conn.execute("SELECT detail FROM identity WHERE id = ?",
                           (result["identity_id"],)).fetchone()
        detail = json.loads(row["detail"]) if row else {}
        detail["fingerprint"] = fingerprint
        conn.execute("UPDATE identity SET detail = ? WHERE id = ?",
                     (json.dumps(detail), result["identity_id"]))
        conn.commit()
    finally:
        if own_conn:
            conn.close()
    return {"ok": True, "identity_id": result["identity_id"],
            "fingerprint": fingerprint, **result}


def fingerprint_and_store(hosts: list,
                          conn: sqlite3.Connection | None = None) -> dict:
    """Fingerprint a batch of targets. One result per target, in order;
    failures are per-host errors, not batch failures."""
    own_conn = conn is None
    if own_conn:
        from app.models import connect
        conn = connect()
    try:
        results = [fingerprint_host(h, conn) for h in hosts]
    finally:
        if own_conn:
            conn.close()
    return {
        "results": results,
        "scanned": sum(1 for r in results if r["ok"]),
        "errors": sum(1 for r in results if not r["ok"]),
    }
