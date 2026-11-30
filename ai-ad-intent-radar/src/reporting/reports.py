"""Daily, evening and weekly reports, built only from what is in the database.
Zero is reported as zero; nothing is filled in to make a report look busy."""
from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from src.config import DATA_DIR, REPORTS_DIR, load
from src.database.db import PIPELINE
from src.timeutil import IST, age_hours, humanize_age, recency_label, to_ist

OPEN_STATUSES = ("Discovered", "Qualified", "Approved", "Contacted", "Replied", "Meeting Booked",
                 "Proposal Sent", "Negotiation")
PRIORITY_ORDER = {"HOT": 0, "HIGH PRIORITY": 1, "QUALIFIED": 2, "NURTURE": 3, "REJECT": 4}
EXPORT_FIELDS = [
    "lead_id", "platform", "source", "title", "url", "published_at", "discovered_at", "business_name",
    "business_website", "author", "role", "country", "industry", "requirement", "excerpt", "summary",
    "budget_amount", "budget_currency", "budget_text", "deadline", "recurring", "intent_category",
    "service_category", "strategic_fit", "buyer_type", "score", "priority", "confidence", "method",
    "portfolio_match", "portfolio_url", "contact_method", "contact_status", "recommended_channel",
    "outreach_draft", "outreach_status", "status", "owner", "last_verified_at", "source_state",
    "next_follow_up", "outcome", "contract_value", "query",
]


def _since(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")


def _sort_key(r):
    return (PRIORITY_ORDER.get(r["priority"], 9), age_hours(r["published_at"]), -(r["budget_amount"] or 0))


def _row_line(r) -> str:
    hours = age_hours(r["published_at"])
    bits = [f"**{r['score']}** {r['priority']}", f"{r['platform']} / {r['source']}",
            f"published {humanize_age(hours)} ago ({recency_label(hours)})"]
    if r["budget_text"]:
        bits.append(f"budget {r['budget_text']}")
    if r["deadline"]:
        bits.append(f"deadline: {r['deadline']}")
    title = re.sub(r"\s+", " ", (r["title"] or "")).strip()[:120]
    return f"- [{r['lead_id']}] {title} - " + " · ".join(bits) + f"\n  - {r['summary']}\n  - Source: {r['url']}"


def source_health(conn, since: str) -> list[dict]:
    rows = conn.execute(
        "SELECT source, status, COUNT(*) n, SUM(posts_fetched) fetched, SUM(leads_added) leads, "
        "MAX(error) err FROM source_runs WHERE started_at >= ? GROUP BY source, status", (since,)).fetchall()
    return [dict(r) for r in rows]


def daily(conn, hours: float = 24) -> str:
    since = _since(hours)
    now = datetime.now(timezone.utc)
    leads = conn.execute("SELECT * FROM leads WHERE discovered_at >= ? AND excluded = 0", (since,)).fetchall()
    leads = sorted(leads, key=_sort_key)
    analysed = conn.execute("SELECT COUNT(*) FROM seen_posts WHERE first_seen >= ?", (since,)).fetchone()[0]
    health = source_health(conn, since)
    ok_sources = {h["source"] for h in health if h["status"] == "ok"}
    failures = [h for h in health if h["status"] != "ok"]
    by_pri = Counter(r["priority"] for r in leads)
    qualified_plus = [r for r in leads if r["priority"] in ("HOT", "HIGH PRIORITY", "QUALIFIED")]
    budgets = [r for r in qualified_plus if r["budget_text"]]
    agency = [r for r in qualified_plus if r["buyer_type"] == "agency"]
    geo = Counter(r["country"] or "not disclosed" for r in qualified_plus)
    service = Counter(r["service_category"] for r in qualified_plus)
    awaiting = conn.execute("SELECT * FROM leads WHERE outreach_status='awaiting_approval' AND status IN "
                            "('Qualified','Discovered') ORDER BY score DESC").fetchall()
    still_open = conn.execute(
        "SELECT * FROM leads WHERE discovered_at < ? AND status IN ('Qualified','Approved','Contacted','Replied',"
        "'Meeting Booked','Proposal Sent','Negotiation') AND source_state != 'deleted' AND priority IN "
        "('HOT','HIGH PRIORITY','QUALIFIED') ORDER BY score DESC LIMIT 15", (since,)).fetchall()
    backfill_note = ""
    if any(r["run_mode"] == "backfill" for r in leads):
        backfill_note = ("\n> Includes leads from the initial 7-day backfill: their publication time is "
                         "shown as-is and older posts are not presented as new requirements.\n")

    out = [f"# Daily AI advertising intent report - {now.astimezone(IST):%Y-%m-%d}",
           f"Window: last {hours:.0f} h, generated {to_ist(now)}.{backfill_note}",
           "## 1. Executive summary",
           f"{len(qualified_plus)} qualified opportunities (HOT {by_pri['HOT']}, HIGH PRIORITY {by_pri['HIGH PRIORITY']}, "
           f"QUALIFIED {by_pri['QUALIFIED']}) from {analysed} posts analysed across {len(ok_sources)} working sources. "
           f"{len(budgets)} disclose a budget; {len(agency)} are agency partnership opportunities. "
           f"{len(awaiting)} outreach drafts are waiting for approval.",
           "## 2. Sources successfully monitored",
           f"{len(ok_sources)}: {', '.join(sorted(ok_sources)) or 'none'}",
           "## 3. Total posts analysed", str(analysed),
           "## 4. Unique opportunities discovered", f"{len(leads)} stored (score >= 30), {len(qualified_plus)} qualified",
           "## 5. HOT leads"] + ([_row_line(r) for r in leads if r["priority"] == "HOT"] or ["0"]) + [
           "## 6. HIGH PRIORITY leads"] + ([_row_line(r) for r in leads if r["priority"] == "HIGH PRIORITY"] or ["0"]) + [
           "## 7. Qualified leads"] + ([_row_line(r) for r in leads if r["priority"] == "QUALIFIED"] or ["0"]) + [
           "## 8. Opportunities with confirmed budgets"] + ([_row_line(r) for r in budgets] or ["0"]) + [
           "## 9. Agency partnership opportunities"] + ([_row_line(r) for r in agency] or ["0"]) + [
           "## 10. Geographic distribution"] + ([f"- {k}: {v}" for k, v in geo.most_common()] or ["0"]) + [
           "## 11. Service demand distribution"] + ([f"- {k}: {v}" for k, v in service.most_common()] or ["0"]) + [
           "## 12. Top ten opportunities"] + ([_row_line(r) for r in qualified_plus[:10]] or ["0"]) + [
           "## 13. Recommended outreach drafts (not sent)"]
    drafts = [r for r in leads if r["outreach_draft"]][:10]
    out += [f"- [{r['lead_id']}] via {r['recommended_channel']}:\n  > {r['outreach_draft']}" for r in drafts] or ["0"]
    out += ["## 14. Leads awaiting approval", str(len(awaiting))]
    out += [f"- [{r['lead_id']}] {r['score']} {r['priority']} - {r['url']}" for r in awaiting[:20]]
    out += ["## 15. Previously discovered opportunities still open"]
    out += [_row_line(r) for r in still_open] or ["0"]
    out += ["## 16. Source access failures"]
    out += [f"- {h['source']}: {h['status']} x{h['n']} - {h['err']}" for h in failures] or ["None"]
    unavailable = load("sources").get("unavailable", {})
    out += [f"- {k}: not monitored - {v}" for k, v in unavailable.items()]
    out += ["## 17. Recommended search improvements"] + recommendations(conn, since)
    return "\n\n".join(out) + "\n"


def recommendations(conn, since: str) -> list[str]:
    recs = []
    rows = conn.execute("SELECT query, COUNT(*) n, SUM(priority IN ('HOT','HIGH PRIORITY','QUALIFIED')) q "
                        "FROM leads WHERE discovered_at >= ? GROUP BY query ORDER BY q DESC", (since,)).fetchall()
    for r in rows[:3]:
        if r["q"]:
            recs.append(f"- Keep '{r['query']}': {r['q']} qualified of {r['n']} stored.")
    noisy = conn.execute(
        "SELECT query, COUNT(*) n FROM seen_posts WHERE first_seen >= ? AND kept = 0 GROUP BY query "
        "ORDER BY n DESC LIMIT 3", (since,)).fetchall()
    for r in noisy:
        recs.append(f"- '{r['query']}' produced {r['n']} rejected/excluded posts: consider narrowing it.")
    if not load("portfolio").get("items"):
        recs.append("- Add approved portfolio items to config/portfolio.yaml so drafts can include real examples.")
    if conn.execute("SELECT COUNT(*) FROM source_runs WHERE source='reddit' AND status='ok'").fetchone()[0] == 0:
        recs.append("- Reddit (primary channel) is not connected: add REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET.")
    return recs or ["- None yet: not enough data."]


def evening(conn) -> str:
    since = _since(12)
    leads = sorted(conn.execute("SELECT * FROM leads WHERE discovered_at >= ? AND excluded = 0 AND priority IN "
                                "('HOT','HIGH PRIORITY','QUALIFIED')", (since,)).fetchall(), key=_sort_key)
    pipeline = conn.execute("SELECT status, COUNT(*) n FROM leads WHERE excluded=0 AND priority IN "
                            "('HOT','HIGH PRIORITY','QUALIFIED') GROUP BY status").fetchall()
    awaiting = conn.execute("SELECT COUNT(*) FROM leads WHERE outreach_status='awaiting_approval' AND status IN "
                            "('Qualified','Discovered')").fetchone()[0]
    now = datetime.now(timezone.utc)
    out = [f"# Evening pipeline update - {now.astimezone(IST):%Y-%m-%d}",
           f"Generated {to_ist(now)}. New qualified opportunities in the last 12 h: {len(leads)}.",
           "## New since this morning"] + ([_row_line(r) for r in leads[:15]] or ["0"]) + [
           "## Pipeline by stage"] + [f"- {s}: {next((p['n'] for p in pipeline if p['status'] == s), 0)}"
                                     for s in PIPELINE] + [
           "## Waiting for your approval", str(awaiting)]
    return "\n\n".join(out) + "\n"


def metrics(conn, since: str) -> dict:
    def count(sql, *args):
        return conn.execute(sql, args).fetchone()[0] or 0

    analysed = count("SELECT COUNT(*) FROM seen_posts WHERE first_seen >= ?", since)
    qualified = count("SELECT COUNT(*) FROM leads WHERE discovered_at >= ? AND priority IN "
                      "('HOT','HIGH PRIORITY','QUALIFIED')", since)
    reached = lambda statuses: count(  # noqa: E731
        "SELECT COUNT(DISTINCT lead_id) FROM status_history WHERE changed_at >= ? AND new_status IN (%s)"
        % ",".join("?" * len(statuses)), since, *statuses)
    sent = reached(PIPELINE[3:10])  # Contacted or later
    replied = reached(PIPELINE[4:10])
    won = count("SELECT COUNT(*) FROM leads WHERE status='Won' AND updated_at >= ?", since)
    lost = count("SELECT COUNT(*) FROM leads WHERE status='Lost' AND updated_at >= ?", since)
    revenue = count("SELECT SUM(contract_value) FROM leads WHERE status='Won' AND updated_at >= ?", since)
    latency = conn.execute(
        "SELECT AVG((julianday(discovered_at) - julianday(published_at)) * 24) FROM leads "
        "WHERE discovered_at >= ? AND run_mode = 'incremental'", (since,)).fetchone()[0]
    monthly_cost = float(load("schedules").get("monthly_operating_cost_usd", 0) or 0)
    return {
        "posts_analysed": analysed, "qualified": qualified,
        "qualification_rate": round(qualified / analysed, 4) if analysed else 0.0,
        "avg_discovery_latency_hours": round(latency, 2) if latency is not None else None,
        "hot": count("SELECT COUNT(*) FROM leads WHERE discovered_at >= ? AND priority='HOT'", since),
        "with_budget": count("SELECT COUNT(*) FROM leads WHERE discovered_at >= ? AND budget_text IS NOT NULL "
                             "AND priority IN ('HOT','HIGH PRIORITY','QUALIFIED')", since),
        "approved": reached(PIPELINE[2:10]), "messages_sent": sent, "replies": replied,
        "reply_rate": round(replied / sent, 3) if sent else None,
        "meetings": reached(PIPELINE[5:10]), "proposals": reached(PIPELINE[6:10]),
        "won": won, "lost": lost, "close_rate": round(won / (won + lost), 3) if won + lost else None,
        "confirmed_revenue": revenue,
        "cost_per_qualified_lead": round(monthly_cost / 4.3 / qualified, 2) if qualified and monthly_cost else None,
    }


def weekly(conn) -> str:
    since = _since(24 * 7)
    m = metrics(conn, since)
    by_source = conn.execute(
        "SELECT platform || ' / ' || source s, COUNT(*) n, SUM(priority IN ('HOT','HIGH PRIORITY','QUALIFIED')) q, "
        "SUM(CASE WHEN status='Won' THEN contract_value ELSE 0 END) rev FROM leads WHERE discovered_at >= ? "
        "GROUP BY s ORDER BY q DESC", (since,)).fetchall()
    by_query = conn.execute(
        "SELECT query, COUNT(*) n, SUM(priority IN ('HOT','HIGH PRIORITY','QUALIFIED')) q, "
        "SUM(CASE WHEN status='Won' THEN contract_value ELSE 0 END) rev FROM leads WHERE discovered_at >= ? "
        "GROUP BY query ORDER BY q DESC LIMIT 15", (since,)).fetchall()
    by_segment = conn.execute(
        "SELECT COALESCE(industry,'unknown') || ' / ' || buyer_type seg, COUNT(*) n, "
        "SUM(CASE WHEN status='Won' THEN contract_value ELSE 0 END) rev FROM leads WHERE discovered_at >= ? "
        "AND priority IN ('HOT','HIGH PRIORITY','QUALIFIED') GROUP BY seg ORDER BY n DESC", (since,)).fetchall()
    services = conn.execute("SELECT service_category, COUNT(*) n FROM leads WHERE discovered_at >= ? AND priority "
                            "IN ('HOT','HIGH PRIORITY','QUALIFIED') GROUP BY service_category ORDER BY n DESC",
                            (since,)).fetchall()
    budgets = [r[0] for r in conn.execute("SELECT budget_text FROM leads WHERE discovered_at >= ? AND "
                                          "budget_text IS NOT NULL", (since,)).fetchall()]
    weak = [r for r in by_source if r["n"] >= 5 and not r["q"]]
    learned = expand_keywords(conn)
    now = datetime.now(timezone.utc)
    out = [f"# Weekly performance analysis - week ending {now.astimezone(IST):%Y-%m-%d}",
           "Potential pipeline value and confirmed revenue are kept separate; only Won deals with a "
           "recorded contract value count as revenue.",
           "## Key metrics"] + [f"- {k.replace('_', ' ')}: {v if v is not None else 'n/a'}" for k, v in m.items()] + [
           "## Sources and communities"] + ([f"- {r['s']}: {r['q'] or 0} qualified / {r['n']} stored, revenue {r['rev'] or 0}"
                                            for r in by_source] or ["0"]) + [
           "## Search phrases"] + ([f"- '{r['query']}': {r['q'] or 0} qualified / {r['n']} stored, revenue {r['rev'] or 0}"
                                   for r in by_query] or ["0"]) + [
           "## Customer segments"] + ([f"- {r['seg']}: {r['n']}, revenue {r['rev'] or 0}" for r in by_segment] or ["0"]) + [
           "## Most requested services"] + ([f"- {r['service_category']}: {r['n']}" for r in services] or ["0"]) + [
           "## Budgets seen"] + ([f"- {b}" for b in budgets[:20]] or ["None disclosed"]) + [
           "## Low-quality sources"] + ([f"- {r['s']}: {r['n']} stored, none qualified" for r in weak] or ["None"]) + [
           "## Automatic low-risk adjustments"] + ([f"- Learned search term: '{t}'" for t in learned] or ["- None this week"]) + [
           "## Needs your approval",
           "- Any change to spending, contact methods, data collection or outreach policy."]
    return "\n\n".join(out) + "\n"


def expand_keywords(conn) -> list[str]:
    cfg = load("search_queries")["auto_expand"]
    if not cfg.get("enabled"):
        return []
    known = {k.lower() for group in load("search_queries")["service_keywords"].values() for k in group}
    rows = conn.execute("SELECT requirement FROM leads WHERE priority IN ('HOT','HIGH PRIORITY','QUALIFIED') "
                        "AND discovered_at >= datetime('now','-30 days') AND requirement IS NOT NULL").fetchall()
    counter = Counter()
    for r in rows:
        words = re.findall(r"[a-z0-9]+", r[0].lower())
        for i in range(len(words) - 1):
            bigram = f"{words[i]} {words[i + 1]}"
            if ("ai" in (words[i], words[i + 1]) or "video" in bigram or "ads" in bigram) and bigram not in known:
                counter[bigram] += 1
    path = DATA_DIR / "learned_keywords.json"
    existing = json.loads(path.read_text()).get("terms", []) if path.exists() else []
    new = [t for t, n in counter.most_common() if n >= cfg["min_occurrences"] and t not in existing]
    terms = (existing + new)[: cfg["max_learned_terms"]]
    if new:
        path.write_text(json.dumps({"terms": terms, "updated": datetime.now(timezone.utc).isoformat()}, indent=2))
    return [t for t in new if t in terms]


def export_csv(conn, where: str = "excluded = 0") -> str:
    rows = conn.execute(f"SELECT * FROM leads WHERE {where} ORDER BY score DESC").fetchall()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(r))
    return buf.getvalue()


def write(name: str, text: str) -> str:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).astimezone(IST).strftime("%Y-%m-%d_%H%M")
    path = REPORTS_DIR / f"{stamp}_{name}.md"
    path.write_text(text)
    return str(path)
