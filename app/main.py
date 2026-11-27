"""NHI Registry API — Sessions 1-7 + the React UI (0.9.0 mounted the
Bolt-designed React frontend at /ui and added the JSON reject endpoint
the UI's Reject action needs; 0.10.0 is the Session 9 frontend pass —
every UI control wired, no backend change).

Run from the repo root:
    .venv/bin/uvicorn app.main:app --reload --port 8000

Endpoints:
    GET  /health
    GET  /stats                          -- totals, orphans, breakdown by type
    GET  /identities?status=orphan       -- full list, filterable by status/type
    GET  /identities/{id}                -- one identity + owner + evidence
    POST /identities/{id}/suggest-owner  -- Session 3: rule-engine suggestion
                                            (read-only, never assigns)
    POST /identities/{id}/assign         -- Session 3: the ONLY way an owner
                                            is set; requires a human approver
    POST /identities/{id}/reject         -- Session 8 (UI): record a human
                                            rejecting a suggestion; audit-only,
                                            assigns nothing (mirrors the
                                            dashboard's /dashboard/reject)
    POST /discovery/scan-certs           -- Session 2: real TLS cert scan
    POST /discovery/fingerprint          -- Session 7: scan + port/service
                                            fingerprint, stored on the row
    GET  /identities/{id}/provenance     -- Session 7: proof chain for an
                                            orphan cert (self-signed anchor
                                            or CA issuance records) + the
                                            attestation step; never invents
                                            an owner
    POST /discovery/import/certspotter   -- Session 6: real certs from
                                            Certificate Transparency logs
    POST /agent/triage                   -- Session 4: governance agent
                                            proposals (proposal-only)
    GET  /owners
    GET  /owners/{owner_id}/review       -- access-review page data
    GET  /                               -- Session 5: HTML dashboard
    GET  /dashboard/review/{owner_id}    -- Session 5: HTML owner review page
    GET  /dashboard/provenance/{id}      -- Session 7: HTML proof-chain page
                                            (same build_provenance() chain
                                            as the JSON endpoint above)
    GET  /ui                             -- Session 8: React UI (Bolt design,
                                            built frontend/dist, SPA)
    POST /seed                           -- rebuild the seeded database (dev only)

Risk flags are computed, not stored: an identity is flagged when it is
an orphan with high/critical privilege, has never been used, or is a
certificate expiring within 30 days of 2026-11-22.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.agent import triage_orphans
from app.dashboard import router as dashboard_router
from app.discovery import fingerprint_and_store, import_domain, scan_and_store
from app.models import connect
from app.ownership import (
    assign_owner,
    build_provenance,
    reject_suggestion,
    suggest_owner,
)
from app import seed as seed_module

app = FastAPI(title="NHI Registry", version="0.10.0")
app.include_router(dashboard_router)

REFERENCE_DATE = date(2026, 11, 22)


def _row_to_identity(row) -> dict:
    d = dict(row)
    d["detail"] = json.loads(d["detail"])
    return d


def _risk_flags(ident: dict) -> list[str]:
    flags: list[str] = []
    if ident["status"] == "orphan" and ident["privilege_level"] in ("high", "critical"):
        flags.append("orphan-high-privilege")
    if ident["last_used_at"] is None:
        flags.append("never-used")
    if ident["type"] == "certificate" and ident["expires_at"]:
        days = (date.fromisoformat(ident["expires_at"]) - REFERENCE_DATE).days
        if days <= 30:
            flags.append(f"cert-expires-in-{days}d")
    return flags


class ScanCertsRequest(BaseModel):
    hosts: list[str | dict]


class CertSpotterRequest(BaseModel):
    domain: str


class AssignRequest(BaseModel):
    owner_id: str
    approved_by: str = Field(min_length=1)

    @field_validator("approved_by")
    @classmethod
    def approver_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("approved_by is required: a human must approve")
        return v


class RejectRequest(BaseModel):
    owner_id: str | None = None
    rejected_by: str = Field(min_length=1)

    @field_validator("rejected_by")
    @classmethod
    def rejecter_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("rejected_by is required: a human must reject")
        return v


class TriageRequest(BaseModel):
    limit: int | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "0.10.0"}


@app.get("/stats")
def stats() -> dict:
    conn = connect()
    total = conn.execute("SELECT COUNT(*) FROM identity").fetchone()[0]
    orphans = conn.execute(
        "SELECT COUNT(*) FROM identity WHERE status='orphan'").fetchone()[0]
    by_type = {r["type"]: r["n"] for r in conn.execute(
        "SELECT type, COUNT(*) n FROM identity GROUP BY type")}
    by_status = {r["status"]: r["n"] for r in conn.execute(
        "SELECT status, COUNT(*) n FROM identity GROUP BY status")}
    conn.close()
    return {"total": total, "orphans": orphans, "by_type": by_type,
            "by_status": by_status}


@app.get("/identities")
def list_identities(
    status: str | None = Query(default=None),
    type: str | None = Query(default=None),  # noqa: A002 - matches the API field
) -> list[dict]:
    conn = connect()
    query = "SELECT * FROM identity WHERE 1=1"
    params: list = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if type:
        query += " AND type = ?"
        params.append(type)
    rows = conn.execute(query + " ORDER BY id", params).fetchall()
    conn.close()
    out = []
    for row in rows:
        ident = _row_to_identity(row)
        ident["risk_flags"] = _risk_flags(ident)
        out.append(ident)
    return out


@app.get("/identities/{identity_id}")
def get_identity(identity_id: str) -> dict:
    conn = connect()
    row = conn.execute("SELECT * FROM identity WHERE id = ?",
                       (identity_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="identity not found")
    ident = _row_to_identity(row)
    ident["risk_flags"] = _risk_flags(ident)
    if ident["owner_id"]:
        ident["owner"] = dict(conn.execute(
            "SELECT * FROM owner WHERE id = ?", (ident["owner_id"],)).fetchone())
        a = conn.execute(
            "SELECT * FROM assignment WHERE identity_id = ?",
            (identity_id,)).fetchone()
        if a:
            assignment = dict(a)
            assignment["evidence"] = json.loads(assignment["evidence"])
            ident["assignment"] = assignment
    conn.close()
    return ident


@app.post("/identities/{identity_id}/suggest-owner")
def suggest_owner_endpoint(identity_id: str) -> dict:
    """Session 3: run the rule engine and return the suggestion.
    Read-only — a suggestion never assigns an owner."""
    conn = connect()
    row = conn.execute("SELECT * FROM identity WHERE id = ?",
                       (identity_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="identity not found")
    ident = _row_to_identity(row)
    suggestion = suggest_owner(conn, ident)
    conn.close()
    if suggestion is None:
        return {"identity_id": identity_id, "suggestion": None,
                "message": "no rule matched — manual investigation needed"}
    return {"identity_id": identity_id, "suggestion": suggestion.to_dict()}


@app.post("/identities/{identity_id}/assign")
def assign_endpoint(identity_id: str, payload: AssignRequest) -> dict:
    """Session 3: the ONLY endpoint that sets an owner. Requires the
    human approver's name; writes assignment + audit_log (see
    app.ownership.assign_owner)."""
    conn = connect()
    try:
        result = assign_owner(conn, identity_id, payload.owner_id,
                              payload.approved_by)
    except ValueError as exc:
        conn.close()
        status = 404 if "not found" in str(exc) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    conn.close()
    return result


@app.post("/identities/{identity_id}/reject")
def reject_endpoint(identity_id: str, payload: RejectRequest) -> dict:
    """Session 8 (React UI): a human rejects the suggested owner.
    Audit-only — mirrors POST /dashboard/reject: writes one audit_log
    row via reject_suggestion() and assigns nothing."""
    conn = connect()
    try:
        result = reject_suggestion(conn, identity_id, payload.owner_id,
                                   payload.rejected_by)
    except ValueError as exc:
        conn.close()
        status = 404 if "not found" in str(exc) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    conn.close()
    return result


@app.post("/discovery/scan-certs")
def scan_certs(payload: ScanCertsRequest) -> dict:
    """Session 2: scan a list of hosts ('host', 'host:port', or
    {'host': ..., 'port': ...}) and store each cert as an identity.
    Unreachable hosts come back as per-host errors, not a failed batch."""
    conn = connect()
    try:
        return scan_and_store(payload.hosts, conn)
    finally:
        conn.close()


@app.post("/discovery/fingerprint")
def fingerprint_certs(payload: ScanCertsRequest) -> dict:
    """Session 7: scan a list of hosts, probe each service, and store the
    fingerprint (self-signed?, port guess, Server header / title /
    redirect) on the identity row. Unreachable hosts come back as
    per-host errors, not a failed batch."""
    conn = connect()
    try:
        return fingerprint_and_store(payload.hosts, conn)
    finally:
        conn.close()


@app.get("/identities/{identity_id}/provenance")
def get_provenance(identity_id: str) -> dict:
    """Session 7: the proof chain for one identity — certificate facts,
    fingerprint, server anchor or issuance records, and the attestation
    step. Read-only; never invents an owner."""
    conn = connect()
    row = conn.execute("SELECT * FROM identity WHERE id = ?",
                       (identity_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="identity not found")
    return build_provenance(_row_to_identity(row))


@app.post("/discovery/import/certspotter")
def import_certspotter(payload: CertSpotterRequest) -> dict:
    """Session 6: import a domain's real certificates from the public
    Certificate Transparency logs (via CertSpotter). Imported certs
    arrive as orphans — CT logs carry no owner data, which is the gap
    this registry exists to close. Bad domains and upstream failures
    come back as an 'error' field, never a crashed request."""
    conn = connect()
    try:
        return import_domain(payload.domain, conn)
    finally:
        conn.close()


@app.post("/agent/triage")
def agent_triage(payload: TriageRequest | None = Body(default=None)) -> dict:
    """Session 4: the governance agent proposes owners for the orphan
    queue and drafts outreach messages. Proposal-only — it writes
    audit_log rows, never assignments."""
    conn = connect()
    try:
        proposals = triage_orphans(conn, limit=payload.limit if payload else None)
    finally:
        conn.close()
    return {"proposals": proposals, "count": len(proposals),
            "note": "proposal-only: a human must approve via "
                    "POST /identities/{id}/assign before any owner is set"}


@app.get("/owners")
def list_owners() -> list[dict]:
    conn = connect()
    rows = conn.execute("SELECT * FROM owner ORDER BY team").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/owners/{owner_id}/review")
def owner_review(owner_id: str) -> dict:
    conn = connect()
    owner = conn.execute("SELECT * FROM owner WHERE id = ?",
                         (owner_id,)).fetchone()
    if owner is None:
        conn.close()
        raise HTTPException(status_code=404, detail="owner not found")
    rows = conn.execute(
        "SELECT * FROM identity WHERE owner_id = ? ORDER BY id",
        (owner_id,)).fetchall()
    conn.close()
    items = []
    for row in rows:
        ident = _row_to_identity(row)
        ident["risk_flags"] = _risk_flags(ident)
        items.append(ident)
    return {"owner": dict(owner), "identities": items,
            "count": len(items)}


@app.post("/seed")
def reseed() -> dict:
    return seed_module.load()


# Session 8: the Bolt-designed React UI, built to frontend/dist and
# served under /ui. The SPA is a single page (views are client state,
# not routes), so StaticFiles with html=True — index.html fallback —
# is enough. Mounted last so it can never shadow an API route or the
# server-rendered dashboard at / and /dashboard/*. If the frontend has
# not been built yet, the API and old dashboard still run fine.
_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    app.mount("/ui", StaticFiles(directory=_FRONTEND_DIST, html=True),
              name="ui")
