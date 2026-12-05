"""SQLite schema, connection handling, and the dossier field list."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS targets (
    id              INTEGER PRIMARY KEY,
    campaign        TEXT    NOT NULL,
    name            TEXT    NOT NULL,
    preferred_name  TEXT,
    email           TEXT,
    phone           TEXT,
    title           TEXT,
    tenure_months   INTEGER,
    manager         TEXT,
    team            TEXT,
    tools           TEXT,
    timezone        TEXT,
    hours           TEXT,
    recent_activity TEXT,
    comm_style      TEXT,
    employee_id     TEXT,
    office          TEXT,
    start_date      TEXT,
    UNIQUE (campaign, name)
);

CREATE TABLE IF NOT EXISTS touches (
    id          INTEGER PRIMARY KEY,
    target_id   INTEGER NOT NULL REFERENCES targets (id) ON DELETE CASCADE,
    template    TEXT    NOT NULL,
    channel     TEXT    NOT NULL,
    lever       TEXT    NOT NULL,
    token       TEXT    NOT NULL UNIQUE,
    sent_at     TEXT    NOT NULL,
    reported_at TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id    INTEGER PRIMARY KEY,
    token TEXT NOT NULL,
    kind  TEXT NOT NULL CHECK (kind IN ('open', 'click', 'submit', 'report')),
    at    TEXT NOT NULL,
    ip    TEXT,
    ua    TEXT
);

CREATE TABLE IF NOT EXISTS constants (
    campaign TEXT NOT NULL,
    key      TEXT NOT NULL,
    value    TEXT NOT NULL,
    PRIMARY KEY (campaign, key)
);

CREATE INDEX IF NOT EXISTS events_token ON events (token, kind, at);
CREATE INDEX IF NOT EXISTS touches_target ON touches (target_id);
"""

# Every field the dossier gate can demand. Order matches the schema so the
# column list can be derived in one place.
DOSSIER_FIELDS = (
    "name",
    "preferred_name",
    "email",
    "phone",
    "title",
    "tenure_months",
    "manager",
    "team",
    "tools",
    "timezone",
    "hours",
    "recent_activity",
    "comm_style",
    "employee_id",
    "office",
    "start_date",
)


def default_path() -> Path:
    """One campaign store per user, wherever the CLI is run from."""
    env = os.environ.get("SKYFISH_DB")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    return root / "skyfish" / "skyfish.db"


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (and initialise) the campaign database."""
    target = Path(path)
    if str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
