"""Session 6 — real-data import from Certificate Transparency logs.

The TLS scanner (Session 2) reads a cert by connecting to a server.
This module reads certs a second, complementary way: from the public
Certificate Transparency (CT) logs, via SSLMate's free CertSpotter
search API (https://api.certspotter.com/v1/issuances).

Why CT logs are real data, not seed data: every publicly trusted
certificate a CA issues must be written to public, append-only CT logs
or browsers reject it. So the logs are a complete, verifiable record
of real certs — real issuers, real DNS names, real expiry dates — for
any public domain. Anyone can re-run the same query and check.

What CT logs do NOT contain: internal/private-CA certs, and any owner
information at all. That is exactly the product gap this registry
exists to close — imported certs therefore arrive as **orphans**, and
the owner side is worked out by the rule engine + a human, same as
scanned certs.

Storage mirrors scanner.store_certificate():
- identity id is derived from the cert itself (``ct-<sha256[:12]>``),
  so re-importing a domain updates rows instead of duplicating them;
- an update refreshes only ``expires_at`` and ``detail`` — an owner a
  human assigned after import is never reset;
- the full CertSpotter record pointers (cert_sha256, dns_names,
  revoked flag, source="certspotter") live in the detail JSON.

Errors never crash the import: a bad domain, an upstream non-200, or
an empty result comes back as ``{"error": ...}`` with zero counts,
the same per-request error style the scanner uses per host.

Known limitation: one API request per import (first page only). The
API paginates with ``after=<id>``; for very large domains later pages
are not fetched yet.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone

import httpx

from app.models import connect

API_URL = "https://api.certspotter.com/v1/issuances"
SOURCE = "certspotter"

# A registered domain: labels of letters/digits/hyphens, at least one
# dot, alphabetic TLD. Deliberately simple — this is input hygiene for
# a demo import, not a DNS library.
_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$")


class CertSpotterError(Exception):
    """Upstream or payload problem, reported to the caller as data."""


def _normalise_domain(domain) -> str:
    return str(domain or "").strip().lower().rstrip(".")


def fetch_issuances(domain: str) -> list[dict]:
    """One GET against the CertSpotter API (first page only).

    No API key is needed for basic queries. ``trust_env`` is left at
    its default (True) so proxy env vars (HTTPS_PROXY etc.) are
    honoured. Raises CertSpotterError on any failure.

    Environment quirk: some sandboxes export NO_PROXY entries with
    bracketed IPv6 literals (e.g. ``[fd8b::1]``), which httpx's env
    parser rejects with ``InvalidURL: Invalid port`` before any
    request is made. Those entries are dropped from the process env
    for the duration of this call only, then restored — the proxy
    itself is still used exactly as configured.
    """
    saved = {}
    for key in ("no_proxy", "NO_PROXY"):
        if key in os.environ and "[" in os.environ[key]:
            saved[key] = os.environ[key]
            os.environ[key] = ",".join(
                p for p in os.environ[key].split(",") if "[" not in p)
    try:
        try:
            with httpx.Client(trust_env=True, timeout=20.0) as client:
                resp = client.get(API_URL, params={
                    "domain": domain,
                    "expand": ["dns_names", "issuer"],
                })
        except httpx.HTTPError as exc:
            raise CertSpotterError(
                f"could not reach CertSpotter: {type(exc).__name__}: {exc}"
            ) from exc
    finally:
        os.environ.update(saved)
    if resp.status_code != 200:
        raise CertSpotterError(
            f"CertSpotter returned HTTP {resp.status_code} for {domain}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise CertSpotterError("CertSpotter returned non-JSON data") from exc
    if not isinstance(data, list):
        raise CertSpotterError("CertSpotter returned an unexpected payload")
    return data


def _identity_id(cert_sha256: str) -> str:
    return f"ct-{cert_sha256.lower()[:12]}"


def issuance_to_cert(issuance: dict, domain: str) -> dict | None:
    """Map one CertSpotter issuance to our certificate shape.
    Returns None for records too incomplete to store."""
    cert_sha256 = issuance.get("cert_sha256")
    dns_names = issuance.get("dns_names") or []
    not_after = issuance.get("not_after")
    if not cert_sha256 or not dns_names or not not_after:
        return None
    issuer = issuance.get("issuer") or {}
    issuer_name = issuer.get("friendly_name") or issuer.get("name") or "unknown"
    not_before = issuance.get("not_before") or ""
    expiry_date = not_after[:10]
    today = datetime.now(timezone.utc).date()
    try:
        days_to_expiry = (
            datetime.fromisoformat(expiry_date).date() - today).days
    except ValueError:
        days_to_expiry = None
    return {
        "identity_id": _identity_id(cert_sha256),
        "name": dns_names[0],
        "created_at": not_before[:10] or expiry_date,
        "not_before": not_before[:10] or None,
        "not_after": expiry_date,
        "days_to_expiry": days_to_expiry,
        "detail": {
            "source": SOURCE,
            "domain": domain,
            "cn": dns_names[0],
            "san": dns_names,
            "dns_names": dns_names,
            "issuer": issuer_name,
            "issuer_name": issuer.get("name"),
            "cert_sha256": cert_sha256,
            "revoked": bool(issuance.get("revoked", False)),
            "not_before": not_before[:10] or None,
            "not_after": expiry_date,
        },
    }


def _find_existing(conn: sqlite3.Connection, cert: dict):
    """Locate the row for this cert: by derived id first, then by the
    cert_sha256 recorded in detail (belt and braces — the id is derived
    from the hash, but a row stored by any future path still dedups)."""
    row = conn.execute("SELECT id FROM identity WHERE id = ?",
                       (cert["identity_id"],)).fetchone()
    if row:
        return row["id"]
    sha = cert["detail"]["cert_sha256"]
    for r in conn.execute(
            "SELECT id, detail FROM identity WHERE type='certificate'"):
        try:
            if json.loads(r["detail"]).get("cert_sha256") == sha:
                return r["id"]
        except ValueError:
            continue
    return None


def store_issuance(conn: sqlite3.Connection, cert: dict) -> str:
    """Insert the cert as an orphan identity, or refresh an existing
    row. Mirrors the scanner: updates touch expires_at + detail only,
    so an assigned owner and status survive a re-import.
    Returns 'imported' (new row) or 'updated'."""
    existing_id = _find_existing(conn, cert)
    if existing_id:
        conn.execute(
            "UPDATE identity SET expires_at = ?, detail = ? WHERE id = ?",
            (cert["not_after"], json.dumps(cert["detail"]), existing_id))
        conn.commit()
        return "updated"
    conn.execute(
        "INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (cert["identity_id"], "certificate", cert["name"], SOURCE,
         cert["created_at"], None, "medium", "orphan", None,
         cert["not_after"], json.dumps(cert["detail"])))
    conn.commit()
    return "imported"


def import_domain(domain, conn: sqlite3.Connection | None = None,
                  fetcher=None) -> dict:
    """Import all (first-page) CT-logged certs for a domain.

    Never raises: every failure mode comes back in the result dict.
    ``fetcher`` is injectable so tests can run without the network.
    """
    domain = _normalise_domain(domain)
    result = {"domain": domain, "imported": 0, "updated": 0,
              "total": 0, "results": [], "error": None}
    if not _DOMAIN_RE.match(domain):
        result["error"] = f"invalid domain: {domain!r}"
        return result
    fetch = fetcher if fetcher is not None else fetch_issuances
    try:
        issuances = fetch(domain)
    except CertSpotterError as exc:
        result["error"] = str(exc)
        return result
    except Exception as exc:  # a fetcher must never crash the import
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    if not issuances:
        result["error"] = f"no certificates found in CT logs for {domain}"
        return result

    own_conn = conn is None
    if own_conn:
        conn = connect()
    try:
        seen: set[str] = set()
        for issuance in issuances:
            cert = issuance_to_cert(issuance, domain)
            if cert is None or cert["identity_id"] in seen:
                continue  # incomplete record, or same cert twice in page
            seen.add(cert["identity_id"])
            outcome = store_issuance(conn, cert)
            result[outcome] += 1
            result["results"].append({
                "identity_id": cert["identity_id"],
                "name": cert["name"],
                "issuer": cert["detail"]["issuer"],
                "not_after": cert["not_after"],
                "outcome": outcome,
            })
    finally:
        if own_conn:
            conn.close()
    result["total"] = result["imported"] + result["updated"]
    if result["total"] == 0:
        result["error"] = (f"no usable certificate records for {domain}")
    return result
