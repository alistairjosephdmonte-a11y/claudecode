"""Re-check open opportunities: flag posts that were deleted, removed or edited."""
from __future__ import annotations

import logging

from src.collectors.base import SourceUnavailable
from src.database.db import now_iso, update_lead
from src.pipeline import build_collectors

log = logging.getLogger("radar.verify")


def verify_open(conn, limit: int = 150) -> dict:
    collectors = {c.name: c for c in build_collectors("all")}
    rows = conn.execute(
        "SELECT lead_id, platform, post_id FROM leads WHERE excluded = 0 AND priority IN "
        "('HOT','HIGH PRIORITY','QUALIFIED') AND status NOT IN ('Won','Lost','Archived','Rejected') "
        "AND published_at >= datetime('now','-30 days') ORDER BY last_verified_at IS NOT NULL, last_verified_at "
        "LIMIT ?", (limit,)).fetchall()
    stats = {"checked": 0, "live": 0, "deleted": 0, "edited": 0, "skipped": 0}
    for r in rows:
        collector = collectors.get(r["platform"])
        if collector is None or not hasattr(collector, "check_alive"):
            stats["skipped"] += 1
            continue
        try:
            state = collector.check_alive(r["post_id"])
        except SourceUnavailable:
            stats["skipped"] += 1
            continue
        except Exception as exc:  # noqa: BLE001
            log.warning("verify %s failed: %s", r["lead_id"], exc)
            stats["skipped"] += 1
            continue
        update_lead(conn, r["lead_id"], source_state=state, last_verified_at=now_iso())
        stats["checked"] += 1
        stats[state] = stats.get(state, 0) + 1
    return stats
