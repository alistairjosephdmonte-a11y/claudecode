from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.config import db_path

PIPELINE = ["Discovered", "Qualified", "Approved", "Contacted", "Replied", "Meeting Booked",
            "Proposal Sent", "Negotiation", "Won", "Lost", "Archived", "Rejected"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    lead_id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    source TEXT,
    post_id TEXT NOT NULL,
    kind TEXT,
    title TEXT,
    url TEXT NOT NULL,
    canonical_url TEXT,
    norm_title TEXT,
    body TEXT,
    published_at TEXT NOT NULL,
    discovered_at TEXT NOT NULL,
    business_name TEXT,
    business_website TEXT,
    author TEXT,
    role TEXT,
    country TEXT,
    industry TEXT,
    requirement TEXT,
    excerpt TEXT,
    summary TEXT,
    budget_amount REAL,
    budget_currency TEXT,
    budget_text TEXT,
    deadline TEXT,
    recurring TEXT,
    intent_category TEXT,
    service_category TEXT,
    strategic_fit TEXT,
    buyer_type TEXT,
    score INTEGER,
    score_breakdown TEXT,
    priority TEXT,
    confidence TEXT,
    method TEXT,
    excluded INTEGER DEFAULT 0,
    exclusion_reason TEXT,
    portfolio_match TEXT,
    portfolio_url TEXT,
    contact_method TEXT,
    contact_status TEXT,
    recommended_channel TEXT,
    outreach_draft TEXT,
    outreach_status TEXT,
    status TEXT DEFAULT 'Discovered',
    owner TEXT,
    last_verified_at TEXT,
    source_state TEXT DEFAULT 'live',
    next_follow_up TEXT,
    outcome TEXT,
    contract_value REAL,
    query TEXT,
    run_mode TEXT,
    updated_at TEXT,
    UNIQUE(platform, post_id)
);
CREATE INDEX IF NOT EXISTS idx_leads_score ON leads(score);
CREATE INDEX IF NOT EXISTS idx_leads_published ON leads(published_at);
CREATE INDEX IF NOT EXISTS idx_leads_norm_title ON leads(norm_title);

CREATE TABLE IF NOT EXISTS lead_sources (
    lead_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    post_id TEXT NOT NULL,
    url TEXT NOT NULL,
    query TEXT,
    added_at TEXT NOT NULL,
    UNIQUE(platform, post_id)
);

CREATE TABLE IF NOT EXISTS seen_posts (
    platform TEXT NOT NULL,
    post_id TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    kept INTEGER DEFAULT 0,
    reason TEXT,
    query TEXT,
    PRIMARY KEY(platform, post_id)
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT,
    trigger TEXT,
    status TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS source_runs (
    run_id TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    posts_fetched INTEGER DEFAULT 0,
    new_posts INTEGER DEFAULT 0,
    leads_added INTEGER DEFAULT 0,
    queries_run INTEGER DEFAULT 0,
    error TEXT,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    lead_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER DEFAULT 0,
    last_attempt_at TEXT,
    last_error TEXT,
    channels TEXT,
    body TEXT
);

CREATE TABLE IF NOT EXISTS status_history (
    lead_id TEXT NOT NULL,
    changed_at TEXT NOT NULL,
    old_status TEXT,
    new_status TEXT,
    note TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(path or db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def session(path=None):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def new_lead_id() -> str:
    return "L-" + uuid.uuid4().hex[:10].upper()


def mark_seen(conn, platform, post_id, kept, reason=None, query=None) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO seen_posts(platform, post_id, first_seen, kept, reason, query) "
        "VALUES (?,?,?,?,?,?)", (platform, post_id, now_iso(), int(kept), reason, query))


def is_seen(conn, platform, post_id) -> bool:
    return conn.execute("SELECT 1 FROM seen_posts WHERE platform=? AND post_id=?",
                        (platform, post_id)).fetchone() is not None


def insert_lead(conn, lead: dict) -> str:
    lead = dict(lead)
    lead.setdefault("lead_id", new_lead_id())
    lead.setdefault("discovered_at", now_iso())
    lead["updated_at"] = now_iso()
    if isinstance(lead.get("score_breakdown"), dict):
        lead["score_breakdown"] = json.dumps(lead["score_breakdown"])
    cols = ",".join(lead)
    marks = ",".join("?" for _ in lead)
    conn.execute(f"INSERT INTO leads({cols}) VALUES ({marks})", list(lead.values()))
    conn.execute(
        "INSERT OR IGNORE INTO lead_sources(lead_id, platform, post_id, url, query, added_at) "
        "VALUES (?,?,?,?,?,?)",
        (lead["lead_id"], lead["platform"], lead["post_id"], lead["url"], lead.get("query"), now_iso()))
    return lead["lead_id"]


def add_source(conn, lead_id, platform, post_id, url, query) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO lead_sources(lead_id, platform, post_id, url, query, added_at) "
        "VALUES (?,?,?,?,?,?)", (lead_id, platform, post_id, url, query, now_iso()))


def update_lead(conn, lead_id: str, **fields) -> None:
    fields["updated_at"] = now_iso()
    sets = ",".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE leads SET {sets} WHERE lead_id=?", [*fields.values(), lead_id])


def set_status(conn, lead_id: str, new_status: str, note: str | None = None) -> None:
    if new_status not in PIPELINE:
        raise ValueError(f"Unknown status {new_status!r}. Use one of: {', '.join(PIPELINE)}")
    row = conn.execute("SELECT status FROM leads WHERE lead_id=?", (lead_id,)).fetchone()
    if row is None:
        raise KeyError(lead_id)
    conn.execute("INSERT INTO status_history VALUES (?,?,?,?,?)",
                 (lead_id, now_iso(), row["status"], new_status, note))
    extra = {"outreach_status": "approved"} if new_status == "Approved" else {}
    update_lead(conn, lead_id, status=new_status, **extra)
