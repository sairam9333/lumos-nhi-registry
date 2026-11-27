"""Data model for the NHI Registry (Session 1).

Tables mirror PROJECT_SPEC.md:
  identity    -- one row per non-human identity
  owner       -- a person/team that can own an identity
  assignment  -- how an identity got its owner (rule / agent / human),
                 with confidence + evidence, never a bare guess
  audit_log   -- every action, who did it and who approved it

Session 1 scope: identity + owner + assignment (seeded). The agent and
the audit-log writes land in Sessions 3-4; the tables exist now so the
schema does not change under the later sessions.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "nhi.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS owner (
    id    TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    team  TEXT NOT NULL,
    email TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS identity (
    id              TEXT PRIMARY KEY,
    type            TEXT NOT NULL CHECK (type IN
                        ('agent', 'service_account', 'api_key',
                         'certificate', 'mcp_server')),
    name            TEXT NOT NULL,
    source          TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    last_used_at    TEXT,
    privilege_level TEXT NOT NULL CHECK (privilege_level IN
                        ('low', 'medium', 'high', 'critical')),
    status          TEXT NOT NULL CHECK (status IN
                        ('owned', 'orphan', 'under_review', 'decommissioned')),
    owner_id        TEXT REFERENCES owner (id),
    expires_at      TEXT,
    detail          TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS assignment (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    identity_id TEXT NOT NULL REFERENCES identity (id),
    owner_id    TEXT NOT NULL REFERENCES owner (id),
    confidence  INTEGER NOT NULL CHECK (confidence BETWEEN 0 AND 100),
    evidence    TEXT NOT NULL DEFAULT '[]',
    method      TEXT NOT NULL CHECK (method IN ('rule', 'agent', 'human')),
    approved_by TEXT,
    approved_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    actor       TEXT NOT NULL,
    action      TEXT NOT NULL,
    identity_id TEXT REFERENCES identity (id),
    detail      TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
"""


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn
