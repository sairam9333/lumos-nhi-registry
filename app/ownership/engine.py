"""Session 3 — deterministic owner-assignment rule engine.

The Qualys discovery playbook, in code. Five rules, evaluated in ranked
order — strongest evidence first — and the first rule that matches wins:

  1. san_app_map   cert SAN/DNS name -> app -> owning team      (conf 92)
  2. tags          team/app tags recorded on the identity       (conf 88)
  3. codeowners    CODEOWNERS-style name pattern -> team        (conf 82)
  4. naming        svc-<team>-* naming convention               (conf 75)
  5. trail         created-by / last-used-by / registry trail   (conf 60)

Every suggestion carries the proposed owner, a confidence, the rule that
fired, and the evidence lines that prove it. No evidence, no suggestion:
an identity no rule can explain comes back as ``None`` and stays a
manual investigation — that honesty is the product.

A suggestion never assigns. ``assign_owner()`` is the ONLY code path
that sets an owner, and it demands a human approver name; it writes the
assignment row and an audit_log row in the same transaction.
"""
from __future__ import annotations

import fnmatch
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime

# Keyword found in a cert name / app tag -> team slug that owns that app.
APP_KEYWORDS = {
    "payments": "payments", "billing": "payments", "stripe": "payments",
    "checkout": "checkout", "cart": "checkout",
    "idp": "identity", "sso": "identity", "identity": "identity",
    "auth": "identity",
    "warehouse": "data", "etl": "data", "data": "data",
    "snowflake": "data",
    "risk": "risk", "fraud": "risk",
    "mobile": "mobile",
    "support": "support", "helpdesk": "support",
    "platform": "platform", "kafka": "platform", "metrics": "platform",
    "ci": "platform", "deploy": "platform", "ingress": "platform",
}

# CODEOWNERS-style patterns, as a platform team would keep them in a repo:
# anything under one of these name patterns belongs to that team.
CODEOWNERS = [
    ("mcp-payments-*", "payments"), ("mcp-warehouse-*", "data"),
    ("mcp-github-*", "platform"), ("mcp-slack-*", "support"),
    ("mcp-risk-*", "risk"), ("mcp-crm-*", "checkout"),
    ("agent-refund-*", "support"), ("agent-triage-*", "support"),
    ("agent-code-review*", "platform"), ("agent-data-*", "data"),
    ("agent-oncall-*", "platform"), ("agent-fraud-*", "risk"),
    ("agent-docs-*", "identity"),
    ("key-stripe-*", "payments"), ("key-sendgrid-*", "support"),
    ("key-datadog-*", "platform"), ("key-snowflake-*", "data"),
    ("key-twilio-*", "identity"), ("key-openai-*", "risk"),
    ("key-checkout-*", "checkout"),
]


@dataclass
class Suggestion:
    owner_id: str
    owner_name: str
    team: str
    confidence: int
    rule: str
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "owner_id": self.owner_id, "owner_name": self.owner_name,
            "team": self.team, "confidence": self.confidence,
            "rule": self.rule, "evidence": self.evidence,
        }


def _owners_by_team(conn: sqlite3.Connection) -> dict[str, dict]:
    rows = conn.execute("SELECT * FROM owner").fetchall()
    return {r["team"].lower(): dict(r) for r in rows}


def _team_slug(value) -> str | None:
    """Map a free-form value to a known team slug, or None."""
    if not value:
        return None
    slug = str(value).strip().lower()
    return slug if slug in _TEAM_SLUGS or slug in APP_KEYWORDS else None


_TEAM_SLUGS = {"payments", "identity", "platform", "data", "checkout",
               "risk", "mobile", "support"}


def _resolve(conn, owners, slug: str | None) -> dict | None:
    if slug is None:
        return None
    team = APP_KEYWORDS.get(slug, slug)
    return owners.get(team)


def _suggest(conn, owners, slug, confidence, rule, evidence) -> Suggestion | None:
    owner = _resolve(conn, owners, slug)
    if owner is None:
        return None
    return Suggestion(owner_id=owner["id"], owner_name=owner["name"],
                      team=owner["team"], confidence=confidence,
                      rule=rule, evidence=evidence)


# --- the five rules, in ranked order -------------------------------------

def rule_san_app_map(conn, ident, owners) -> Suggestion | None:
    """Rule 1: a certificate's SAN/DNS name names the app it serves."""
    if ident["type"] != "certificate":
        return None
    detail = ident["detail"]
    dns_names = list(detail.get("san") or []) + [ident["name"]]
    for dns in dns_names:
        first_label = dns.split(".")[0]
        for token in first_label.split("-"):
            slug = _team_slug(token)
            if slug:
                team = APP_KEYWORDS.get(slug, slug)
                return _suggest(
                    conn, owners, slug, 92, "san_app_map",
                    [f"SAN {dns} names app keyword '{token}'",
                     f"app-owner map: '{token}' -> {team} team"])
    return None


def rule_tags(conn, ident, owners) -> Suggestion | None:
    """Rule 2: tags recorded on the identity itself (team/app/owner)."""
    tags = ident["detail"].get("tags") or {}
    for key in ("team", "app", "owner"):
        slug = _team_slug(tags.get(key))
        if slug:
            team = APP_KEYWORDS.get(slug, slug)
            return _suggest(
                conn, owners, slug, 88, "tags",
                [f"tag {key}={tags[key]} recorded on the identity",
                 f"tag value maps to the {team} team"])
    return None


def rule_codeowners(conn, ident, owners) -> Suggestion | None:
    """Rule 3: CODEOWNERS-style pattern for this service/agent/key name."""
    for pattern, team in CODEOWNERS:
        if fnmatch.fnmatch(ident["name"], pattern):
            return _suggest(
                conn, owners, team, 82, "codeowners",
                [f"CODEOWNERS pattern '{pattern}' covers {ident['name']}",
                 f"pattern is owned by the {team} team"])
    return None


def rule_naming(conn, ident, owners) -> Suggestion | None:
    """Rule 4: the svc-<team>-* naming convention."""
    name = ident["name"]
    if name.startswith("svc-"):
        token = name.split("-")[1] if len(name.split("-")) > 1 else ""
        slug = _team_slug(token)
        if slug:
            team = APP_KEYWORDS.get(slug, slug)
            return _suggest(
                conn, owners, slug, 75, "naming",
                [f"name follows the svc-{token}-* convention",
                 f"convention prefix svc-{token}- is the {team} team"])
    return None


def rule_trail(conn, ident, owners) -> Suggestion | None:
    """Rule 5: the paper trail — who created, rotated, registered, or
    hosts this identity. Weakest evidence, so lowest confidence."""
    detail = ident["detail"]
    trail_fields = [
        ("created_by", "created by the {team} team"),
        ("last_used_by", "last used by the {team} team"),
        ("last_rotated_by", "last rotated by the {team} team"),
        ("human_owner_team", "agent registry lists human owner team '{value}'"),
        ("namespace", "deployed in namespace '{value}', run by the {team} team"),
    ]
    for field_name, template in trail_fields:
        slug = _team_slug(detail.get(field_name))
        if slug:
            team = APP_KEYWORDS.get(slug, slug)
            return _suggest(
                conn, owners, slug, 60, "trail",
                [template.format(team=team, value=detail[field_name]),
                 "trail evidence only — confirm with the team"])
    return None


RULES = [rule_san_app_map, rule_tags, rule_codeowners, rule_naming, rule_trail]


def suggest_owner(conn: sqlite3.Connection, ident: dict) -> Suggestion | None:
    """Run the rules in ranked order; first match wins. ``ident`` is an
    identity dict whose ``detail`` is already parsed JSON."""
    owners = _owners_by_team(conn)
    for rule in RULES:
        suggestion = rule(conn, ident, owners)
        if suggestion is not None:
            return suggestion
    return None


def assign_owner(conn: sqlite3.Connection, identity_id: str, owner_id: str,
                 approved_by: str) -> dict:
    """The ONLY way an owner gets set. Requires a human approver.

    Writes the assignment row (method 'human', carrying the rule
    evidence when the human approved the suggested owner) and an
    audit_log row, then flips the identity to status 'owned'.
    Raises ValueError on bad input — the API layer turns that into 4xx.
    """
    if not approved_by or not approved_by.strip():
        raise ValueError("approved_by is required: a human must approve")
    ident = conn.execute("SELECT * FROM identity WHERE id = ?",
                         (identity_id,)).fetchone()
    if ident is None:
        raise ValueError(f"identity not found: {identity_id}")
    owner = conn.execute("SELECT * FROM owner WHERE id = ?",
                         (owner_id,)).fetchone()
    if owner is None:
        raise ValueError(f"owner not found: {owner_id}")

    ident_dict = dict(ident)
    ident_dict["detail"] = json.loads(ident_dict["detail"])
    suggestion = suggest_owner(conn, ident_dict)
    if suggestion is not None and suggestion.owner_id == owner_id:
        confidence, evidence = suggestion.confidence, suggestion.evidence
    else:
        confidence = 0
        evidence = ["no rule evidence — direct human assignment "
                    f"by {approved_by.strip()}"]

    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO assignment (identity_id, owner_id, confidence, evidence,"
        " method, approved_by, approved_at) VALUES (?,?,?,?,?,?,?)",
        (identity_id, owner_id, confidence, json.dumps(evidence),
         "human", approved_by.strip(), now))
    conn.execute("UPDATE identity SET owner_id = ?, status = 'owned'"
                 " WHERE id = ?", (owner_id, identity_id))
    conn.execute(
        "INSERT INTO audit_log (actor, action, identity_id, detail, created_at)"
        " VALUES (?,?,?,?,?)",
        ("human", "assign_owner", identity_id,
         f"approved_by={approved_by.strip()}; owner={owner_id}; "
         f"confidence={confidence}", now))
    conn.commit()
    return {
        "assignment_id": cur.lastrowid, "identity_id": identity_id,
        "owner_id": owner_id, "owner_name": owner["name"],
        "team": owner["team"], "confidence": confidence,
        "evidence": evidence, "method": "human",
        "approved_by": approved_by.strip(), "approved_at": now,
    }


def reject_suggestion(conn: sqlite3.Connection, identity_id: str,
                      owner_id: str | None, rejected_by: str) -> dict:
    """Record a human rejecting a suggested owner. Audit-only, exactly
    like the dashboard's reject flow: it writes one audit_log row and
    assigns NOTHING — the identity stays an orphan, no assignment row
    is created. Requires the human's name, same as assign_owner().
    Raises ValueError on bad input — the API layer turns that into 4xx.
    """
    if not rejected_by or not rejected_by.strip():
        raise ValueError("rejected_by is required: a human must reject")
    ident = conn.execute("SELECT id FROM identity WHERE id = ?",
                         (identity_id,)).fetchone()
    if ident is None:
        raise ValueError(f"identity not found: {identity_id}")
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO audit_log (actor, action, identity_id, detail,"
        " created_at) VALUES (?,?,?,?,?)",
        ("human", "reject_suggestion", identity_id,
         f"rejected_by={rejected_by.strip()}; proposed_owner={owner_id}",
         now))
    conn.commit()
    return {
        "identity_id": identity_id, "action": "reject_suggestion",
        "proposed_owner": owner_id, "rejected_by": rejected_by.strip(),
        "rejected_at": now,
    }
