from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Optional

from . import config
from .models import Lead, LeadStatus, utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    lead_id TEXT PRIMARY KEY,
    post_key TEXT UNIQUE NOT NULL,
    platform TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    norm_title TEXT,
    content_hash TEXT,
    score INTEGER NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    published_at TEXT NOT NULL,
    discovered_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_leads_score ON leads(score);
CREATE INDEX IF NOT EXISTS ix_leads_url ON leads(canonical_url);
CREATE INDEX IF NOT EXISTS ix_leads_hash ON leads(content_hash);

CREATE TABLE IF NOT EXISTS seen_posts (
    post_key TEXT PRIMARY KEY,
    first_seen TEXT NOT NULL,
    platform TEXT NOT NULL,
    score INTEGER,
    lead_id TEXT,
    published_at TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL,
    source TEXT NOT NULL,
    ok INTEGER,
    posts_fetched INTEGER DEFAULT 0,
    posts_analysed INTEGER DEFAULT 0,
    new_leads INTEGER DEFAULT 0,
    note TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    lead_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    delivered_channels TEXT NOT NULL DEFAULT '[]',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    delivered INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL,
    at TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    note TEXT
);

CREATE TABLE IF NOT EXISTS outreach_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL,
    at TEXT NOT NULL,
    event TEXT NOT NULL,           -- sent | replied_positive | replied_negative | meeting | proposal | won | lost
    value REAL,
    note TEXT
);

CREATE TABLE IF NOT EXISTS source_state (
    source TEXT PRIMARY KEY,
    last_run_at TEXT,
    state TEXT NOT NULL DEFAULT '{}'
);
"""


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


class Database:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or config.DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---- leads -------------------------------------------------------
    def upsert_lead(self, lead: Lead, post_key: str, canonical_url: str, norm_title: str) -> None:
        with self.tx() as c:
            c.execute(
                """INSERT INTO leads(lead_id, post_key, platform, canonical_url, norm_title, content_hash,
                       score, priority, status, published_at, discovered_at, updated_at, data)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(lead_id) DO UPDATE SET score=excluded.score, priority=excluded.priority,
                       status=excluded.status, updated_at=excluded.updated_at, data=excluded.data""",
                (lead.lead_id, post_key, lead.platform, canonical_url, norm_title, lead.content_hash,
                 lead.score, lead.priority, lead.status.value, iso(lead.published_at),
                 iso(lead.discovered_at), iso(utcnow()), lead.model_dump_json()),
            )

    def save_lead(self, lead: Lead) -> None:
        with self.tx() as c:
            c.execute(
                "UPDATE leads SET score=?, priority=?, status=?, updated_at=?, data=? WHERE lead_id=?",
                (lead.score, lead.priority, lead.status.value, iso(utcnow()), lead.model_dump_json(), lead.lead_id),
            )

    def get_lead(self, lead_id: str) -> Optional[Lead]:
        row = self.conn.execute("SELECT data FROM leads WHERE lead_id=?", (lead_id,)).fetchone()
        return Lead.model_validate_json(row["data"]) if row else None

    def find_by_key(self, post_key: str) -> Optional[Lead]:
        row = self.conn.execute("SELECT data FROM leads WHERE post_key=?", (post_key,)).fetchone()
        return Lead.model_validate_json(row["data"]) if row else None

    def find_by_url(self, url: str) -> Optional[Lead]:
        row = self.conn.execute("SELECT data FROM leads WHERE canonical_url=?", (url,)).fetchone()
        return Lead.model_validate_json(row["data"]) if row else None

    def find_by_hash(self, content_hash: str) -> Optional[Lead]:
        row = self.conn.execute("SELECT data FROM leads WHERE content_hash=?", (content_hash,)).fetchone()
        return Lead.model_validate_json(row["data"]) if row else None

    def recent_leads(self, days: int) -> list[Lead]:
        since = iso(utcnow() - timedelta(days=days))
        rows = self.conn.execute("SELECT data FROM leads WHERE discovered_at >= ?", (since,)).fetchall()
        return [Lead.model_validate_json(r["data"]) for r in rows]

    def all_leads(self) -> list[Lead]:
        rows = self.conn.execute("SELECT data FROM leads ORDER BY score DESC, published_at DESC").fetchall()
        return [Lead.model_validate_json(r["data"]) for r in rows]

    def set_status(self, lead_id: str, status: LeadStatus, note: str | None = None) -> Lead:
        lead = self.get_lead(lead_id)
        if lead is None:
            raise KeyError(lead_id)
        previous = lead.status
        lead.status = status
        self.save_lead(lead)
        with self.tx() as c:
            c.execute(
                "INSERT INTO status_history(lead_id, at, from_status, to_status, note) VALUES(?,?,?,?,?)",
                (lead_id, iso(utcnow()), previous.value, status.value, note),
            )
        return lead

    # ---- seen posts --------------------------------------------------
    def seen(self, post_key: str) -> bool:
        return self.conn.execute("SELECT 1 FROM seen_posts WHERE post_key=?", (post_key,)).fetchone() is not None

    def mark_seen(self, post_key: str, platform: str, score: int | None, lead_id: str | None,
                  published_at: datetime) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT OR IGNORE INTO seen_posts(post_key, first_seen, platform, score, lead_id, published_at) "
                "VALUES(?,?,?,?,?,?)",
                (post_key, iso(utcnow()), platform, score, lead_id, iso(published_at)),
            )

    # ---- runs --------------------------------------------------------
    def start_run(self, mode: str, source: str) -> int:
        with self.tx() as c:
            cur = c.execute("INSERT INTO runs(started_at, mode, source) VALUES(?,?,?)",
                            (iso(utcnow()), mode, source))
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, ok: bool, fetched: int, analysed: int, new: int, note: str = "") -> None:
        with self.tx() as c:
            c.execute(
                "UPDATE runs SET finished_at=?, ok=?, posts_fetched=?, posts_analysed=?, new_leads=?, note=? WHERE id=?",
                (iso(utcnow()), int(ok), fetched, analysed, new, note[:2000], run_id),
            )

    def runs_since(self, since: datetime) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM runs WHERE started_at >= ? ORDER BY id", (iso(since),)).fetchall()

    # ---- source state ------------------------------------------------
    def get_state(self, source: str) -> dict:
        row = self.conn.execute("SELECT last_run_at, state FROM source_state WHERE source=?", (source,)).fetchone()
        if not row:
            return {}
        state = json.loads(row["state"])
        state["_last_run_at"] = row["last_run_at"]
        return state

    def set_state(self, source: str, state: dict) -> None:
        state = {k: v for k, v in state.items() if not k.startswith("_")}
        with self.tx() as c:
            c.execute(
                "INSERT INTO source_state(source, last_run_at, state) VALUES(?,?,?) "
                "ON CONFLICT(source) DO UPDATE SET last_run_at=excluded.last_run_at, state=excluded.state",
                (source, iso(utcnow()), json.dumps(state)),
            )

    # ---- alerts ------------------------------------------------------
    def alert_exists(self, lead_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM alerts WHERE lead_id=?", (lead_id,)).fetchone() is not None

    def create_alert(self, lead_id: str, payload: str) -> None:
        with self.tx() as c:
            c.execute("INSERT OR IGNORE INTO alerts(lead_id, created_at, payload) VALUES(?,?,?)",
                      (lead_id, iso(utcnow()), payload))

    def pending_alerts(self, max_attempts: int = 5) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM alerts WHERE delivered=0 AND attempts < ? ORDER BY created_at", (max_attempts,)
        ).fetchall()

    def update_alert(self, lead_id: str, delivered_channels: list[str], delivered: bool, error: str | None) -> None:
        with self.tx() as c:
            c.execute(
                "UPDATE alerts SET delivered_channels=?, delivered=?, attempts=attempts+1, last_error=? WHERE lead_id=?",
                (json.dumps(delivered_channels), int(delivered), error, lead_id),
            )

    # ---- outreach outcomes --------------------------------------------
    def log_outreach(self, lead_id: str, event: str, value: float | None = None, note: str | None = None) -> None:
        with self.tx() as c:
            c.execute("INSERT INTO outreach_log(lead_id, at, event, value, note) VALUES(?,?,?,?,?)",
                      (lead_id, iso(utcnow()), event, value, note))

    def outreach_events(self, since: datetime | None = None) -> list[sqlite3.Row]:
        if since:
            return self.conn.execute("SELECT * FROM outreach_log WHERE at >= ?", (iso(since),)).fetchall()
        return self.conn.execute("SELECT * FROM outreach_log").fetchall()

    def count_seen(self, since: datetime) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM seen_posts WHERE first_seen >= ?", (iso(since),)).fetchone()[0]
