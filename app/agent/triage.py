"""Session 4 — the governance agent (proposal-only, by design).

The agent triages the orphan queue: for every orphaned identity it runs
the deterministic rule engine (Session 3), and produces a *proposal* —
proposed owner, confidence, evidence, and a drafted outreach message to
that owner. It then writes one audit_log row per proposal saying what
it proposed.

What it can NEVER do is the whole point of the design: the agent has no
code path to an assignment. It imports ``suggest_owner`` (read-only)
and deliberately does NOT import ``assign_owner``. Ownership changes
only when a human calls the assign endpoint. An agent that could assign
its own proposals would be grading its own homework.

Drafting works with zero external dependencies: the message is built
deterministically from the identity + evidence. If ANTHROPIC_API_KEY is
set AND the anthropic SDK happens to be installed, the draft is
optionally polished by Claude — and any failure there silently falls
back to the deterministic draft. No key, no network, same behaviour.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

from app.ownership import suggest_owner

_PRIVILEGE_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def draft_outreach(ident: dict, suggestion) -> str:
    """Deterministic draft message to the proposed owner (or, when no
    rule matched, an investigation note for the governance team)."""
    used = ident["last_used_at"] or "never"
    if suggestion is None:
        return (
            f"Investigation needed: '{ident['name']}' ({ident['type']}, "
            f"{ident['privilege_level']} privilege, created "
            f"{ident['created_at']}, last used {used}) has no owner and "
            "no rule could find evidence of one. Please check with the "
            "platform team who created it and whether it is still needed."
        )
    evidence_lines = "\n".join(f"  - {e}" for e in suggestion.evidence)
    return (
        f"Hi {suggestion.owner_name} — is this yours?\n"
        f"'{ident['name']}' ({ident['type']}, {ident['privilege_level']} "
        f"privilege) was created on {ident['created_at']} and last used "
        f"{used}, and it currently has no registered owner.\n"
        f"The evidence points to the {suggestion.team} team "
        f"(confidence {suggestion.confidence}/100):\n{evidence_lines}\n"
        "If it is yours, a human approver can confirm ownership in the "
        "NHI Registry. If it is not, tell us who it might belong to."
    )


def _polish_with_claude(text: str) -> str:
    """Optional Claude polish of a draft. Any problem at all — no key,
    no SDK, no network, API error — returns the original text."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return text
    try:
        import anthropic  # optional dependency, not in requirements.txt

        client = anthropic.Anthropic()
        msg = client.messages.create(
            model="claude-sonnet-4-5", max_tokens=400,
            messages=[{"role": "user", "content":
                       "Rewrite this identity-governance outreach message "
                       "to be shorter and friendlier, keeping every fact "
                       "(names, dates, evidence, confidence) exactly as "
                       f"written:\n\n{text}"}])
        polished = "".join(b.text for b in msg.content
                           if getattr(b, "type", None) == "text").strip()
        return polished or text
    except Exception:
        return text


def triage_orphans(conn: sqlite3.Connection, limit: int | None = None,
                   polish: bool = True) -> list[dict]:
    """Produce one proposal per orphaned identity, riskiest first, and
    audit-log each proposal. Writes audit_log rows ONLY — never an
    assignment, never an identity update."""
    rows = conn.execute(
        "SELECT * FROM identity WHERE status = 'orphan'").fetchall()
    orphans = []
    for row in rows:
        ident = dict(row)
        ident["detail"] = json.loads(ident["detail"])
        orphans.append(ident)
    orphans.sort(key=lambda i: (_PRIVILEGE_RANK[i["privilege_level"]],
                                i["created_at"]))
    if limit is not None:
        orphans = orphans[:limit]

    now = datetime.now().isoformat(timespec="seconds")
    proposals = []
    for ident in orphans:
        suggestion = suggest_owner(conn, ident)
        draft = draft_outreach(ident, suggestion)
        if polish:
            draft = _polish_with_claude(draft)
        proposals.append({
            "identity_id": ident["id"],
            "identity_name": ident["name"],
            "type": ident["type"],
            "privilege_level": ident["privilege_level"],
            "proposed_owner": (suggestion.to_dict()
                               if suggestion is not None else None),
            "confidence": suggestion.confidence if suggestion else 0,
            "evidence": suggestion.evidence if suggestion else [],
            "draft_message": draft,
        })
        conn.execute(
            "INSERT INTO audit_log (actor, action, identity_id, detail,"
            " created_at) VALUES (?,?,?,?,?)",
            ("agent", "propose_owner", ident["id"],
             json.dumps({"proposed_owner_id":
                         suggestion.owner_id if suggestion else None,
                         "confidence":
                         suggestion.confidence if suggestion else 0,
                         "rule": suggestion.rule if suggestion else None}),
             now))
    conn.commit()
    return proposals
