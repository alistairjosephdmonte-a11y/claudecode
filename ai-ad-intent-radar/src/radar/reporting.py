from __future__ import annotations

import csv
import io
import json
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import config
from .db import Database
from .models import Lead, LeadStatus, utcnow

PRIORITY_ORDER = {"HOT": 0, "HIGH PRIORITY": 1, "QUALIFIED": 2, "NURTURE": 3, "REJECT": 4}
ATTRIBUTION = {"remoteok": "Job listings via Remote OK (remoteok.com)",
               "remotive": "Job listings via Remotive (remotive.com)",
               "hackernews": "Hacker News via the HN Search API by Algolia"}


def tz() -> ZoneInfo:
    return ZoneInfo(config.load("schedules").get("timezone", "Asia/Kolkata"))


def local(dt: datetime) -> str:
    return dt.astimezone(tz()).strftime("%d %b %Y %H:%M IST")


def sort_key(lead: Lead):
    return (PRIORITY_ORDER.get(lead.priority, 9), lead.post_age_hours, -(lead.budget_usd or 0))


def active(lead: Lead) -> bool:
    return lead.status not in (LeadStatus.EXCLUDED, LeadStatus.ARCHIVED, LeadStatus.REJECTED, LeadStatus.LOST)


def bullets(items) -> list[str]:
    items = list(items)
    return items or ["- none"]


def _line(lead: Lead) -> str:
    company = f" | {lead.business_name}" if lead.business_name else ""
    budget = f" | budget {lead.budget_text}" if lead.budget_text else ""
    return (f"- **{lead.score} {lead.priority}** · {lead.recency_class} ({lead.post_age_hours:.0f}h) · "
            f"{lead.platform} {lead.source}{company}{budget}\n"
            f"  [{lead.title[:110]}]({lead.url})\n"
            f"  _{lead.summary}_ · intent: {lead.intent_category} · confidence: {lead.confidence} · id `{lead.lead_id}`")


def daily_report(db: Database, label: str = "Daily intelligence report", hours: int = 24) -> str:
    now = utcnow()
    since = now - timedelta(hours=hours)
    runs = db.runs_since(since)
    leads_all = db.all_leads()
    window = [l for l in leads_all if l.discovered_at >= since]
    fresh = sorted([l for l in window if active(l)], key=sort_key)
    hot = [l for l in fresh if l.priority == "HOT"]
    high = [l for l in fresh if l.priority == "HIGH PRIORITY"]
    qualified = [l for l in fresh if l.priority == "QUALIFIED"]
    budgets = [l for l in fresh if l.budget_text and l.score >= 50]
    agency = [l for l in fresh if l.engagement == "recurring" and "agency" in f"{l.title} {l.excerpt}".lower()]
    queue = sorted([l for l in leads_all if l.status == LeadStatus.AWAITING_APPROVAL], key=sort_key)
    still_open = sorted([l for l in leads_all if l.discovered_at < since and active(l) and l.score >= 50
                         and l.status not in (LeadStatus.WON,)], key=sort_key)
    excluded = [l for l in window if l.status == LeadStatus.EXCLUDED]

    ok_sources = sorted({r["source"] for r in runs if r["ok"]})
    failed = [r for r in runs if not r["ok"]]
    analysed = sum(r["posts_analysed"] or 0 for r in runs)
    fetched = sum(r["posts_fetched"] or 0 for r in runs)
    geo = Counter(l.country or "Not disclosed" for l in fresh if l.score >= 50)
    demand = Counter(t for l in fresh if l.score >= 50 for t in (l.service_requirement or "").split(": ", 1)[-1].split(", ") if t)

    out = [f"# {label}", f"Generated {local(now)} · window: last {hours}h", ""]
    out += ["## 1. Executive summary",
            f"{len(fresh)} new opportunities scored 30+ ({len(hot)} HOT, {len(high)} HIGH PRIORITY, "
            f"{len(qualified)} QUALIFIED) from {analysed} newly analysed posts across {len(ok_sources)} working sources. "
            f"{len(queue)} outreach drafts await approval. " +
            ("No qualified opportunities were found in this window." if not (hot or high or qualified) else ""), ""]
    out += ["## 2. Sources monitored",
            f"Working: {', '.join(ok_sources) or 'none'} · Runs: {len(runs)} · Posts fetched: {fetched} · Newly analysed: {analysed}", ""]
    out += ["## 3. Counts",
            f"- Unique opportunities (30+): {len(fresh)}", f"- HOT: {len(hot)}", f"- HIGH PRIORITY: {len(high)}",
            f"- QUALIFIED: {len(qualified)}", f"- With confirmed budget (score 50+): {len(budgets)}",
            f"- Agency partnership opportunities: {len(agency)}", f"- Excluded/flagged: {len(excluded)}", ""]
    out += ["## 4. Geographic distribution (score 50+)", *bullets(f"- {k}: {v}" for k, v in geo.most_common()), ""]
    out += ["## 5. Service demand (score 50+)", *bullets(f"- {k}: {v}" for k, v in demand.most_common(10)), ""]
    out += ["## 6. Top ten opportunities", *bullets(_line(l) for l in fresh[:10]), ""]
    out += ["## 7. Outreach drafts awaiting approval"]
    for l in queue[:15]:
        out += [f"### {l.score} {l.priority} · {l.title[:90]}", f"Source: {l.url}", f"Channel: {l.outreach_channel}",
                f"Portfolio: {l.portfolio_match}", "```", l.outreach_draft or "", "```",
                f"Approve: `python main.py approve {l.lead_id}` · Reject: `python main.py reject {l.lead_id}`", ""]
    if not queue:
        out += ["- none", ""]
    out += ["## 8. Earlier opportunities still open", *bullets(_line(l) for l in still_open[:10]), ""]
    out += ["## 9. Source access failures"]
    out += [f"- {r['source']} ({r['started_at'][:16]}Z): {r['note']}" for r in failed] or ["- none"]
    unavailable = config.load("sources").get("unavailable", [])
    out += [f"- {u['name']}: not connected - {u['reason']}" for u in unavailable]
    out += ["", "## 10. Recommended search improvements", *recommendations(db, fresh, runs), ""]
    out += ["---", "Attribution: " + "; ".join(ATTRIBUTION[p] for p in sorted({l.platform for l in fresh}) if p in ATTRIBUTION)]
    return "\n".join(out)


def recommendations(db: Database, fresh: list[Lead], runs) -> list[str]:
    recs = []
    by_source = Counter(r["source"] for r in runs if r["ok"])
    qual_by_source = Counter(l.platform for l in fresh if l.score >= 50)
    for src in by_source:
        if qual_by_source[src] == 0:
            recs.append(f"- {src}: no qualified leads in this window; keep monitoring, review after 7 days.")
    excl = Counter(l.exclusion_reason for l in fresh if l.exclusion_reason)
    for reason, n in excl.most_common(3):
        recs.append(f"- {n} posts excluded as '{reason}' - spot-check a few for false negatives.")
    if any(not r["ok"] and "reddit" in r["source"] for r in runs):
        recs.append("- Reddit is the primary channel and is not connected: add REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET.")
    return recs or ["- No changes recommended from this window's evidence."]


def weekly_report(db: Database) -> str:
    now = utcnow()
    since = now - timedelta(days=7)
    runs = db.runs_since(since)
    leads = [l for l in db.all_leads() if l.discovered_at >= since]
    events = db.outreach_events(since)
    q = [l for l in leads if l.score >= 50 and l.status != LeadStatus.EXCLUDED]
    analysed = sum(r["posts_analysed"] or 0 for r in runs)
    sent = sum(1 for e in events if e["event"] == "sent")
    pos = sum(1 for e in events if e["event"] == "replied_positive")
    meetings = sum(1 for e in events if e["event"] == "meeting")
    proposals = sum(1 for e in events if e["event"] == "proposal")
    won = [e for e in events if e["event"] == "won"]
    revenue = sum(e["value"] or 0 for e in won)
    latency = [ (l.discovered_at - l.published_at).total_seconds() / 3600 for l in q
                if (l.discovered_at - l.published_at) < timedelta(days=2)]
    out = [f"# Weekly performance analysis", f"Generated {local(now)} · window: last 7 days", "",
           "## Funnel",
           f"- Posts analysed: {analysed}",
           f"- Qualified opportunities (50+): {len(q)} · qualification rate: {len(q) / analysed:.1%}" if analysed else "- Qualified opportunities: 0",
           f"- HOT leads per day: {sum(1 for l in q if l.priority == 'HOT') / 7:.1f}",
           f"- Leads with disclosed budgets: {sum(1 for l in q if l.budget_text)}",
           f"- Approved for outreach: {sum(1 for l in leads if l.status in (LeadStatus.APPROVED, LeadStatus.CONTACTED, LeadStatus.REPLIED))}",
           f"- Messages actually sent: {sent}",
           f"- Positive replies: {pos} · reply rate: {pos / sent:.0%}" if sent else "- Positive replies: 0 (no messages sent, reply rate n/a)",
           f"- Meetings booked: {meetings} · proposals: {proposals} · won: {len(won)}",
           f"- Confirmed revenue: {revenue:,.0f} (contracted only; pipeline estimates excluded)",
           f"- Avg discovery latency (fresh leads): {sum(latency) / len(latency):.1f}h" if latency else "- Avg discovery latency: n/a",
           "", "## Sources"]
    by_src = Counter(r["source"] for r in runs if r["ok"])
    for src, n in by_src.most_common():
        qn = sum(1 for l in q if l.platform == src)
        out.append(f"- {src}: {n} successful runs, {qn} qualified leads")
    out += ["", "## Communities / boards"]
    out += [f"- {k}: {v}" for k, v in Counter(l.source for l in q).most_common(10)] or ["- none"]
    out += ["", "## Search queries that found qualified leads"]
    out += [f"- `{k}`: {v}" for k, v in Counter(l.query for l in q).most_common(10)] or ["- none"]
    out += ["", "## Segments", *bullets(f"- {k}: {v}" for k, v in Counter(l.industry or 'unknown' for l in q).most_common(8))]
    out += ["", "## Budgets disclosed", *bullets([f"- {l.budget_text} ({l.title[:60]})" for l in q if l.budget_text][:10])]
    out += ["", "## Recommendations"]
    weak = [s for s in by_src if not any(l.platform == s for l in q)]
    out += [f"- {s}: produced no qualified leads this week; consider lowering its frequency." for s in weak]
    out += ["- Material changes (new paid sources, contact methods, outreach policy) need your approval."]
    return "\n".join(out)


def export_csv(leads: list[Lead]) -> str:
    fields = ["lead_id", "priority", "score", "status", "recency_class", "post_age_hours", "platform", "source",
              "title", "url", "published_at", "discovered_at", "business_name", "business_website", "author_handle",
              "professional_role", "country", "industry", "service_requirement", "budget_text", "currency",
              "budget_usd", "deadline", "engagement", "intent_category", "confidence", "exclusion_reason",
              "portfolio_match", "outreach_channel", "contact_status", "outreach_draft", "query", "owner",
              "next_follow_up", "outcome", "contract_value"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for l in leads:
        row = json.loads(l.model_dump_json())
        row["status"] = l.status.value
        w.writerow(row)
    return buf.getvalue()


def write(name: str, content: str) -> str:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.REPORTS_DIR / name
    path.write_text(content, encoding="utf-8")
    return str(path)
