"""One monitoring cycle: collect -> qualify -> score -> dedupe -> store -> draft -> alert."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

from src.collectors.base import SourceUnavailable
from src.collectors.bluesky import BlueskyCollector
from src.collectors.hackernews import HackerNewsCollector
from src.collectors.reddit import RedditCollector
from src.config import load
from src.database import db
from src.deduplication.dedupe import canonical_url, find_duplicate, normalize_title
from src.models import RawPost
from src.notifications import notify
from src.outreach import drafts, portfolio
from src.qualification import llm
from src.qualification.rules import classify
from src.scoring.scorer import final_priority, score

log = logging.getLogger("radar.pipeline")

COLLECTORS = {"reddit": RedditCollector, "hackernews": HackerNewsCollector, "bluesky": BlueskyCollector}
STORE_MIN_SCORE = 30


def build_collectors(tier: str) -> list:
    cfg = load("sources")
    out = []
    for name, cls in COLLECTORS.items():
        scfg = cfg.get(name, {})
        if not scfg.get("enabled"):
            continue
        if tier != "all" and scfg.get("tier") != tier:
            continue
        out.append(cls(scfg))
    return out


def process_post(conn, post: RawPost, run_mode: str, now: datetime | None = None) -> str:
    """Returns 'seen', 'excluded', 'rejected', 'duplicate' or 'stored'."""
    if db.is_seen(conn, post.platform, post.post_id):
        return "seen"
    q = classify(post)
    breakdown = score(q, post.published_at, now)
    priority = final_priority(q, breakdown)
    if not q.excluded and priority in ("HOT", "HIGH PRIORITY", "QUALIFIED") and llm.enabled():
        q = llm.review(post, q)
        breakdown = score(q, post.published_at, now)
        priority = final_priority(q, breakdown)
    if q.excluded:
        db.mark_seen(conn, post.platform, post.post_id, False, q.exclusion_reason, post.query)
        return "excluded"
    if breakdown.total < STORE_MIN_SCORE or priority == "REJECT":
        db.mark_seen(conn, post.platform, post.post_id, False, f"score {breakdown.total}", post.query)
        return "rejected"
    dup = find_duplicate(conn, post.platform, post.post_id, post.url, post.title, post.body, post.author)
    if dup:
        db.add_source(conn, dup, post.platform, post.post_id, post.url, post.query)
        db.mark_seen(conn, post.platform, post.post_id, True, f"duplicate of {dup}", post.query)
        return "duplicate"

    lead = {
        "platform": post.platform, "source": post.source, "post_id": post.post_id, "kind": post.kind,
        "title": post.title[:300], "url": post.url, "canonical_url": canonical_url(post.url),
        "norm_title": normalize_title(post.title), "body": post.body[:8000],
        "published_at": post.published_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "author": post.author, "business_name": q.business_name, "business_website": q.business_website,
        "role": q.role, "country": q.country, "industry": q.industry, "requirement": q.requirement,
        "excerpt": (q.requirement or post.body[:280] or post.title)[:280], "summary": q.summary,
        "budget_amount": q.budget_amount, "budget_currency": q.budget_currency, "budget_text": q.budget_text,
        "deadline": q.deadline, "recurring": q.recurring, "intent_category": q.intent_category,
        "service_category": q.service_category, "strategic_fit": q.strategic_fit, "buyer_type": q.buyer_type,
        "score": breakdown.total, "score_breakdown": breakdown.model_dump(), "priority": priority,
        "confidence": q.confidence, "method": q.method, "excluded": 0,
        "status": "Qualified" if priority in ("HOT", "HIGH PRIORITY", "QUALIFIED") else "Discovered",
        "query": post.query, "run_mode": run_mode, "source_state": "live",
    }
    match = portfolio.match(q.industry, q.buyer_type, post.text)
    lead["portfolio_match"] = match["name"]
    lead["portfolio_url"] = match["url"]
    method, status, channel = drafts.contact_plan(lead, q.contact_email, q.do_not_contact)
    lead.update(contact_method=method, contact_status=status, recommended_channel=channel)
    if priority in ("HOT", "HIGH PRIORITY") and not q.do_not_contact:
        lead["outreach_draft"] = drafts.draft(lead, match)
        lead["outreach_status"] = "awaiting_approval"
    db.insert_lead(conn, lead)
    db.mark_seen(conn, post.platform, post.post_id, True, priority, post.query)
    return "stored"


def run_collect(tier: str = "high", backfill_days: float | None = None, trigger: str = "manual") -> dict:
    run_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc)
    summary = {"run_id": run_id, "sources": {}}
    with db.session() as conn:
        first_run = conn.execute("SELECT COUNT(*) FROM runs WHERE mode LIKE 'collect%'").fetchone()[0] == 0
        days = backfill_days if backfill_days is not None else (
            load("schedules").get("backfill_days", 7) if first_run else 1)
        mode = "backfill" if days >= 2 else "incremental"
        since = now - timedelta(days=days)
        conn.execute("INSERT INTO runs(run_id, started_at, mode, trigger, status) VALUES (?,?,?,?,?)",
                     (run_id, db.now_iso(), f"collect:{tier}:{mode}", trigger, "running"))
        conn.commit()
        for collector in build_collectors(tier):
            started = db.now_iso()
            counts = {"seen": 0, "excluded": 0, "rejected": 0, "duplicate": 0, "stored": 0}
            status, error, fetched = "ok", None, 0
            try:
                posts = collector.collect(since)
                fetched = len(posts)
                for post in posts:
                    counts[process_post(conn, post, mode, now)] += 1
                conn.commit()
            except SourceUnavailable as exc:
                status, error = "unavailable", str(exc)
            except Exception as exc:  # noqa: BLE001 - one source must not stop the others
                status, error = "error", f"{type(exc).__name__}: {exc}"
                log.exception("source %s failed", collector.name)
                conn.commit()
            new_posts = fetched - counts["seen"]
            conn.execute("INSERT INTO source_runs VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (run_id, collector.name, status, fetched, new_posts, counts["stored"],
                          collector.queries_run, error, started, db.now_iso()))
            summary["sources"][collector.name] = {"status": status, "error": error, "fetched": fetched,
                                                  "queries": collector.queries_run, **counts}
            log.info(json.dumps({"event": "source_done", "run": run_id, "source": collector.name,
                                 "status": status, "error": error, "fetched": fetched, **counts}))
        summary["alerts_queued"] = notify.queue_alerts(conn)
        summary["alerts"] = notify.deliver_pending(conn)
        conn.execute("UPDATE runs SET finished_at=?, status=?, notes=? WHERE run_id=?",
                     (db.now_iso(), "done", json.dumps(summary), run_id))
    return summary


def requalify(conn, now: datetime | None = None) -> dict:
    """Re-run the current rules over stored leads (after a rule or focus change) and forget
    earlier rejections so the next collection re-evaluates those posts."""
    stats = {"kept": 0, "rejected": 0}
    for r in conn.execute("SELECT * FROM leads WHERE excluded = 0").fetchall():
        post = RawPost(platform=r["platform"], source=r["source"], post_id=r["post_id"], url=r["url"],
                       title=r["title"] or "", body=r["body"] or "", author=r["author"],
                       published_at=r["published_at"], query=r["query"], kind=r["kind"] or "post")
        q = classify(post)
        breakdown = score(q, post.published_at, now)
        priority = final_priority(q, breakdown)
        if q.excluded or priority == "REJECT":
            reason = q.exclusion_reason or "no longer matches the target focus"
            db.update_lead(conn, r["lead_id"], excluded=1, exclusion_reason=reason, priority="REJECT",
                           outreach_status=None)
            if r["status"] in ("Discovered", "Qualified"):
                db.set_status(conn, r["lead_id"], "Rejected", f"requalify: {reason}")
            stats["rejected"] += 1
        else:
            db.update_lead(conn, r["lead_id"], score=breakdown.total, priority=priority,
                           score_breakdown=json.dumps(breakdown.model_dump()), service_category=q.service_category,
                           intent_category=q.intent_category)
            stats["kept"] += 1
    stats["forgotten_rejections"] = conn.execute("DELETE FROM seen_posts WHERE kept = 0").rowcount
    return stats
