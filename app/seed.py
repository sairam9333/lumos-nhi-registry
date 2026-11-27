"""Seed data for Session 1: 60 non-human identities, 24 orphaned (40%).

The story the demo tells: a mid-size company with four NHI sources
(TLS certs, cloud IAM, AI agents/MCP servers, Kubernetes service
accounts) and no single owner list. ~40% have no owner at all -- the
exact orphan problem from the Qualys discovery project.

Owned identities carry an assignment row with method + confidence +
evidence, so the owner is always provable, never asserted. Orphans
carry no assignment row.

Run:  python -m app.seed   (from the repo root; rebuilds data/nhi.db)
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.models import DB_PATH, init_db

ROOT = Path(__file__).resolve().parent.parent
SEED_JSON = ROOT / "data" / "seed.json"

OWNERS = [
    {"id": "own-01", "name": "Priya Nair", "team": "Payments", "email": "priya.nair@example.com"},
    {"id": "own-02", "name": "Daniel Kim", "team": "Identity", "email": "daniel.kim@example.com"},
    {"id": "own-03", "name": "Sofia Reyes", "team": "Platform", "email": "sofia.reyes@example.com"},
    {"id": "own-04", "name": "Arjun Mehta", "team": "Data", "email": "arjun.mehta@example.com"},
    {"id": "own-05", "name": "Lena Fischer", "team": "Checkout", "email": "lena.fischer@example.com"},
    {"id": "own-06", "name": "Omar Haddad", "team": "Risk", "email": "omar.haddad@example.com"},
    {"id": "own-07", "name": "Grace Liu", "team": "Mobile", "email": "grace.liu@example.com"},
    {"id": "own-08", "name": "Tom Becker", "team": "Support", "email": "tom.becker@example.com"},
]

# (name, source, owner_id or None, privilege, created, last_used, expires, detail)
CERTS = [
    ("payments-api.internal.example.com", "tls-scan", "own-01", "high", "2025-06-02", "2026-11-20", "2027-06-02", {"cn": "payments-api.internal.example.com", "san": ["payments-api.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("checkout.internal.example.com", "tls-scan", "own-05", "high", "2025-05-14", "2026-11-21", "2027-05-14", {"cn": "checkout.internal.example.com", "san": ["checkout.internal.example.com", "checkout-2.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("idp-sso.internal.example.com", "tls-scan", "own-02", "critical", "2025-03-01", "2026-11-22", "2027-03-01", {"cn": "idp-sso.internal.example.com", "san": ["idp-sso.internal.example.com"], "issuer": "Example Internal CA", "key_type": "ECDSA-P256"}),
    ("warehouse-etl.internal.example.com", "tls-scan", "own-04", "medium", "2025-08-19", "2026-11-18", "2027-08-19", {"cn": "warehouse-etl.internal.example.com", "san": ["warehouse-etl.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("risk-scoring.internal.example.com", "tls-scan", "own-06", "high", "2025-09-30", "2026-11-15", "2027-09-30", {"cn": "risk-scoring.internal.example.com", "san": ["risk-scoring.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("mobile-api.internal.example.com", "tls-scan", "own-07", "medium", "2025-07-11", "2026-11-21", "2027-07-11", {"cn": "mobile-api.internal.example.com", "san": ["mobile-api.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("support-portal.internal.example.com", "tls-scan", "own-08", "low", "2025-04-22", "2026-11-10", "2027-04-22", {"cn": "support-portal.internal.example.com", "san": ["support-portal.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("legacy-billing.internal.example.com", "tls-scan", None, "high", "2024-02-08", "2026-10-02", "2026-12-04", {"cn": "legacy-billing.internal.example.com", "san": ["legacy-billing.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("old-vpn-gateway.internal.example.com", "tls-scan", None, "critical", "2023-11-17", None, "2026-12-19", {"cn": "old-vpn-gateway.internal.example.com", "san": ["old-vpn-gateway.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("staging-metrics.internal.example.com", "tls-scan", None, "low", "2025-01-25", "2026-08-30", "2027-01-25", {"cn": "staging-metrics.internal.example.com", "san": ["staging-metrics.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("kafka-broker-03.internal.example.com", "tls-scan", None, "medium", "2024-09-05", "2026-11-19", "2027-09-05", {"cn": "kafka-broker-03.internal.example.com", "san": ["kafka-broker-03.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("unknown-host-10-4-22-18.internal.example.com", "tls-scan", None, "high", "2024-05-16", "2026-11-01", "2027-05-16", {"cn": "unknown-host-10-4-22-18.internal.example.com", "san": ["unknown-host-10-4-22-18.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("platform-ingress.internal.example.com", "tls-scan", "own-03", "high", "2025-10-03", "2026-11-22", "2027-10-03", {"cn": "platform-ingress.internal.example.com", "san": ["platform-ingress.internal.example.com"], "issuer": "Example Internal CA", "key_type": "ECDSA-P256"}),
    ("data-lake-gw.internal.example.com", "tls-scan", "own-04", "medium", "2025-02-27", "2026-11-17", "2027-02-27", {"cn": "data-lake-gw.internal.example.com", "san": ["data-lake-gw.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
    ("ci-runner-07.internal.example.com", "tls-scan", None, "medium", "2025-12-01", "2026-11-05", "2027-12-01", {"cn": "ci-runner-07.internal.example.com", "san": ["ci-runner-07.internal.example.com"], "issuer": "Example Internal CA", "key_type": "RSA-2048"}),
]

SERVICE_ACCOUNTS = [
    ("svc-payments-settlements", "aws-iam", "own-01", "high", "2024-06-10", "2026-11-22", None, {"arn": "arn:aws:iam::123456789012:user/svc-payments-settlements", "tags": {"team": "payments", "app": "settlements"}}),
    ("svc-checkout-orders", "aws-iam", "own-05", "high", "2024-08-01", "2026-11-22", None, {"arn": "arn:aws:iam::123456789012:user/svc-checkout-orders", "tags": {"team": "checkout", "app": "orders"}}),
    ("svc-identity-sync", "aws-iam", "own-02", "critical", "2024-03-15", "2026-11-21", None, {"arn": "arn:aws:iam::123456789012:user/svc-identity-sync", "tags": {"team": "identity", "app": "sync"}}),
    ("svc-data-pipeline", "k8s", "own-04", "medium", "2025-01-20", "2026-11-20", None, {"namespace": "data", "service_account": "data-pipeline", "cluster": "prod-us"}),
    ("svc-platform-deploy", "k8s", "own-03", "high", "2024-11-02", "2026-11-22", None, {"namespace": "platform", "service_account": "deploy", "cluster": "prod-us"}),
    ("svc-risk-features", "aws-iam", "own-06", "medium", "2025-04-14", "2026-11-16", None, {"arn": "arn:aws:iam::123456789012:user/svc-risk-features", "tags": {"team": "risk", "app": "features"}}),
    ("svc-mobile-push", "aws-iam", "own-07", "low", "2025-09-09", "2026-11-19", None, {"arn": "arn:aws:iam::123456789012:user/svc-mobile-push", "tags": {"team": "mobile", "app": "push"}}),
    ("svc-legacy-reports", "aws-iam", None, "medium", "2023-08-21", "2026-09-14", None, {"arn": "arn:aws:iam::123456789012:user/svc-legacy-reports", "tags": {}}),
    ("svc-batch-nightly", "k8s", None, "medium", "2024-01-30", None, None, {"namespace": "batch", "service_account": "nightly", "cluster": "prod-us"}),
    ("svc-temp-migration-2024", "aws-iam", None, "high", "2024-05-02", "2026-02-11", None, {"arn": "arn:aws:iam::123456789012:user/svc-temp-migration-2024", "tags": {}}),
    ("svc-support-exports", "k8s", None, "low", "2025-06-18", "2026-11-08", None, {"namespace": "support", "service_account": "exports", "cluster": "prod-us"}),
    ("svc-qa-loadtest", "k8s", None, "low", "2025-03-08", None, None, {"namespace": "qa", "service_account": "loadtest", "cluster": "staging"}),
]

API_KEYS = [
    ("key-stripe-prod", "aws-iam", "own-01", "critical", "2024-07-01", "2026-11-22", None, {"scope": "payments:charge, payments:refund", "last_rotated": "2026-08-01"}),
    ("key-sendgrid-marketing", "aws-iam", "own-08", "low", "2025-02-10", "2026-11-20", None, {"scope": "email:send", "last_rotated": "2026-10-15"}),
    ("key-datadog-ingest", "aws-iam", "own-03", "medium", "2024-12-05", "2026-11-22", None, {"scope": "metrics:write", "last_rotated": "2026-09-01"}),
    ("key-snowflake-etl", "aws-iam", "own-04", "high", "2025-05-23", "2026-11-21", None, {"scope": "warehouse:read, warehouse:write", "last_rotated": "2026-07-20"}),
    ("key-twilio-verify", "aws-iam", "own-02", "medium", "2025-08-30", "2026-11-18", None, {"scope": "sms:send", "last_rotated": "2026-10-02"}),
    ("key-openai-summaries", "aws-iam", "own-06", "medium", "2026-01-12", "2026-11-19", None, {"scope": "llm:complete", "last_rotated": "2026-10-28"}),
    ("key-legacy-erp-sync", "aws-iam", None, "high", "2023-10-19", "2026-10-27", None, {"scope": "erp:read, erp:write", "last_rotated": "2024-03-11"}),
    ("key-unknown-webhook", "aws-iam", None, "high", "2024-04-26", "2026-11-03", None, {"scope": "webhooks:receive", "last_rotated": "2024-04-26"}),
    ("key-old-mapbox", "aws-iam", None, "low", "2023-06-14", None, None, {"scope": "maps:read", "last_rotated": "2023-06-14"}),
    ("key-partner-feed-x", "aws-iam", None, "medium", "2025-11-02", "2026-11-12", None, {"scope": "feed:read", "last_rotated": "2025-11-02"}),
    ("key-analytics-export", "aws-iam", None, "low", "2024-09-17", "2026-08-22", None, {"scope": "analytics:export", "last_rotated": "2025-01-09"}),
    ("key-checkout-fraud", "aws-iam", "own-05", "high", "2025-03-19", "2026-11-21", None, {"scope": "fraud:score", "last_rotated": "2026-09-25"}),
]

AGENTS = [
    ("agent-refund-helper", "agent-registry", "own-08", "medium", "2026-02-03", "2026-11-22", None, {"model": "claude-sonnet", "tools": ["refunds.read", "refunds.create"], "human_owner_team": "support"}),
    ("agent-triage-inbox", "agent-registry", "own-08", "medium", "2026-03-11", "2026-11-21", None, {"model": "claude-sonnet", "tools": ["tickets.read", "tickets.tag"], "human_owner_team": "support"}),
    ("agent-code-review", "agent-registry", "own-03", "medium", "2026-04-25", "2026-11-20", None, {"model": "claude-sonnet", "tools": ["repos.read", "pr.comment"], "human_owner_team": "platform"}),
    ("agent-data-analyst", "agent-registry", "own-04", "high", "2026-05-30", "2026-11-19", None, {"model": "claude-sonnet", "tools": ["warehouse.query"], "human_owner_team": "data"}),
    ("agent-oncall-summary", "agent-registry", "own-03", "low", "2026-06-14", "2026-11-18", None, {"model": "claude-haiku", "tools": ["incidents.read"], "human_owner_team": "platform"}),
    ("agent-fraud-queue", "agent-registry", "own-06", "high", "2026-07-22", "2026-11-22", None, {"model": "claude-sonnet", "tools": ["fraud.read", "fraud.flag"], "human_owner_team": "risk"}),
    ("agent-docs-writer", "agent-registry", "own-02", "low", "2026-08-09", "2026-11-15", None, {"model": "claude-haiku", "tools": ["docs.write"], "human_owner_team": "identity"}),
    ("agent-experiment-x", "agent-registry", None, "high", "2026-09-01", "2026-11-04", None, {"model": "claude-sonnet", "tools": ["warehouse.query", "warehouse.write"], "human_owner_team": None}),
    ("agent-slack-helper", "agent-registry", None, "medium", "2026-09-19", None, None, {"model": "claude-haiku", "tools": ["slack.post"], "human_owner_team": None}),
    ("agent-procurement-bot", "agent-registry", None, "high", "2026-10-05", "2026-10-28", None, {"model": "claude-sonnet", "tools": ["vendors.read", "po.create"], "human_owner_team": None}),
    ("agent-legacy-chat", "agent-registry", None, "medium", "2025-12-12", "2026-07-30", None, {"model": "claude-haiku", "tools": ["chat.reply"], "human_owner_team": None}),
]

MCP_SERVERS = [
    ("mcp-payments-tools", "agent-registry", "own-01", "high", "2026-03-02", "2026-11-22", None, {"tools": ["charge", "refund", "payout"], "transport": "streamable-http"}),
    ("mcp-warehouse-tools", "agent-registry", "own-04", "high", "2026-04-16", "2026-11-21", None, {"tools": ["query", "schema"], "transport": "streamable-http"}),
    ("mcp-github-tools", "agent-registry", "own-03", "medium", "2026-05-08", "2026-11-20", None, {"tools": ["repo.read", "pr.create"], "transport": "stdio"}),
    ("mcp-slack-tools", "agent-registry", "own-08", "low", "2026-06-27", "2026-11-19", None, {"tools": ["channel.post"], "transport": "streamable-http"}),
    ("mcp-risk-tools", "agent-registry", "own-06", "medium", "2026-07-15", "2026-11-18", None, {"tools": ["score.read"], "transport": "streamable-http"}),
    ("mcp-crm-tools", "agent-registry", "own-05", "medium", "2026-08-21", "2026-11-17", None, {"tools": ["customer.read", "order.read"], "transport": "streamable-http"}),
    ("mcp-orphan-1", "agent-registry", None, "high", "2026-09-12", "2026-11-02", None, {"tools": ["db.write", "db.delete"], "transport": "streamable-http"}),
    ("mcp-orphan-2", "agent-registry", None, "medium", "2026-10-01", None, None, {"tools": ["files.read"], "transport": "stdio"}),
    ("mcp-orphan-3", "agent-registry", None, "low", "2026-10-19", "2026-10-30", None, {"tools": ["search.web"], "transport": "stdio"}),
    ("mcp-orphan-4", "agent-registry", None, "critical", "2026-10-26", "2026-11-06", None, {"tools": ["secrets.read", "deploy.run"], "transport": "streamable-http"}),
]

# Evidence is built per identity in build_rows() from its own name and
# its owner's team, so no row claims evidence that belongs to another row.
EVIDENCE_TEMPLATES = {
    "certificate": (92, "SAN {name} matches app", "CODEOWNERS: {team} team"),
    "service_account": (88, "IAM/K8s tag team={team_slug}", "naming convention svc-{team_slug}-*"),
    "api_key": (85, "key scope matches {team} app", "last rotated by {team} team"),
    "agent": (80, "agent registered by {team} team", "tools scoped to {team} app"),
    "mcp_server": (82, "server registered by {team} team", "tools scoped to {team} app"),
}


def build_rows() -> tuple[list[dict], list[dict]]:
    identities: list[dict] = []
    assignments: list[dict] = []
    n = 0
    for kind, rows in [
        ("certificate", CERTS),
        ("service_account", SERVICE_ACCOUNTS),
        ("api_key", API_KEYS),
        ("agent", AGENTS),
        ("mcp_server", MCP_SERVERS),
    ]:
        for name, source, owner_id, priv, created, last_used, expires, detail in rows:
            n += 1
            ident = {
                "id": f"nhi-{n:03d}",
                "type": kind,
                "name": name,
                "source": source,
                "created_at": created,
                "last_used_at": last_used,
                "privilege_level": priv,
                "status": "owned" if owner_id else "orphan",
                "owner_id": owner_id,
                "expires_at": expires,
                "detail": detail,
            }
            identities.append(ident)
            if owner_id:
                team = next(o["team"] for o in OWNERS if o["id"] == owner_id)
                conf, *ev_tpl = EVIDENCE_TEMPLATES[kind]
                ev = [t.format(name=name, team=team,
                               team_slug=team.lower()) for t in ev_tpl]
                assignments.append({
                    "identity_id": ident["id"],
                    "owner_id": owner_id,
                    "confidence": conf,
                    "evidence": ev,
                    "method": "rule",
                    "approved_by": "seed",
                    "approved_at": created,
                })
    assert len(identities) == 60, len(identities)
    assert sum(1 for i in identities if i["status"] == "orphan") == 24
    return identities, assignments


def load(db_path: Path = DB_PATH) -> dict:
    identities, assignments = build_rows()
    conn = init_db(db_path)
    # audit_log and assignment reference identity/owner, so they are
    # cleared first (Sessions 3-4 write audit rows; Session 1 never did,
    # which is why the original order happened to work back then).
    conn.execute("DELETE FROM audit_log")
    conn.execute("DELETE FROM assignment")
    conn.execute("DELETE FROM identity")
    conn.execute("DELETE FROM owner")
    for o in OWNERS:
        conn.execute("INSERT INTO owner VALUES (?,?,?,?)",
                     (o["id"], o["name"], o["team"], o["email"]))
    for i in identities:
        conn.execute(
            "INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (i["id"], i["type"], i["name"], i["source"], i["created_at"],
             i["last_used_at"], i["privilege_level"], i["status"],
             i["owner_id"], i["expires_at"], json.dumps(i["detail"])),
        )
    for a in assignments:
        conn.execute(
            "INSERT INTO assignment (identity_id, owner_id, confidence, evidence,"
            " method, approved_by, approved_at) VALUES (?,?,?,?,?,?,?)",
            (a["identity_id"], a["owner_id"], a["confidence"],
             json.dumps(a["evidence"]), a["method"], a["approved_by"], a["approved_at"]),
        )
    conn.commit()
    counts = {
        "identities": len(identities),
        "orphans": sum(1 for i in identities if i["status"] == "orphan"),
        "owners": len(OWNERS),
    }
    conn.close()
    SEED_JSON.parent.mkdir(parents=True, exist_ok=True)
    SEED_JSON.write_text(json.dumps(
        {"owners": OWNERS, "identities": identities}, indent=2))
    return counts


if __name__ == "__main__":
    print(load())
