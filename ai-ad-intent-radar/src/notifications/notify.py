"""Alert delivery. Every alert is stored in the alerts table first (the dashboard view),
then sent to whichever channels have credentials. Failed sends are retried with backoff."""
from __future__ import annotations

import logging
import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import httpx

from src.config import load
from src.database.db import now_iso
from src.timeutil import age_hours, humanize_age, to_ist

log = logging.getLogger("radar.notify")


def configured_channels() -> list[str]:
    ch = []
    if os.environ.get("SLACK_WEBHOOK_URL"):
        ch.append("slack")
    if os.environ.get("DISCORD_WEBHOOK_URL"):
        ch.append("discord")
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        ch.append("telegram")
    if os.environ.get("SMTP_HOST") and os.environ.get("ALERT_EMAIL_TO"):
        ch.append("email")
    return ch


def send(channel: str, subject: str, text: str) -> None:
    if channel == "slack":
        httpx.post(os.environ["SLACK_WEBHOOK_URL"], json={"text": f"*{subject}*\n{text}"}, timeout=20).raise_for_status()
    elif channel == "discord":
        httpx.post(os.environ["DISCORD_WEBHOOK_URL"], json={"content": f"**{subject}**\n{text}"[:1990]},
                   timeout=20).raise_for_status()
    elif channel == "telegram":
        token = os.environ["TELEGRAM_BOT_TOKEN"]
        httpx.post(f"https://api.telegram.org/bot{token}/sendMessage",
                   json={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": f"{subject}\n\n{text}"[:4000],
                         "disable_web_page_preview": True}, timeout=20).raise_for_status()
    elif channel == "email":
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", "radar@localhost"))
        msg["To"] = os.environ["ALERT_EMAIL_TO"]
        msg.set_content(text)
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587)), timeout=30) as s:
            s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
    else:
        raise ValueError(channel)


def alert_text(lead) -> str:
    hours = age_hours(lead["published_at"])
    budget = lead["budget_text"] or "not disclosed"
    portfolio = lead["portfolio_match"] or "none"
    if lead["portfolio_url"]:
        portfolio += f" ({lead['portfolio_url']})"
    return "\n".join([
        "HOT AI ADVERTISING OPPORTUNITY",
        f"Lead score: {lead['score']}/100 ({lead['priority']})",
        f"Published: {to_ist(lead['published_at'])} ({humanize_age(hours)} ago)",
        f"Discovered: {to_ist(lead['discovered_at'])}",
        f"Platform: {lead['platform']} / {lead['source']}",
        f"Company: {lead['business_name'] or 'not disclosed'}",
        f"Requirement: {lead['requirement'] or lead['title']}",
        f"Budget: {budget}",
        f"Deadline: {lead['deadline'] or 'not stated'}",
        f"Why it qualifies: {lead['intent_category']} intent, {lead['service_category']} relevance, "
        f"{lead['strategic_fit']} fit",
        f"Original source: {lead['url']}",
        f"Recommended portfolio: {portfolio}",
        f"Suggested outreach (awaiting approval): {lead['outreach_draft'] or '-'}",
        f"Contact method: {lead['contact_method']}",
    ])


def queue_alerts(conn) -> int:
    cfg = load("scoring")["alerts"]
    rows = conn.execute(
        "SELECT * FROM leads WHERE score >= ? AND excluded = 0 AND priority = 'HOT' "
        "AND lead_id NOT IN (SELECT lead_id FROM alerts)", (cfg["min_score"],)).fetchall()
    queued = 0
    for lead in rows:
        if age_hours(lead["published_at"]) > cfg["max_age_hours"]:
            continue
        conn.execute("INSERT INTO alerts(lead_id, created_at, status, attempts, body) VALUES (?,?,?,?,?)",
                     (lead["lead_id"], now_iso(), "pending", 0, alert_text(lead)))
        queued += 1
    return queued


def deliver_pending(conn) -> dict:
    cfg = load("scoring")["alerts"]
    channels = configured_channels()
    stats = {"sent": 0, "failed": 0, "dashboard_only": 0}
    now = datetime.now(timezone.utc)
    for a in conn.execute("SELECT * FROM alerts WHERE status IN ('pending','retry')").fetchall():
        if not channels:
            conn.execute("UPDATE alerts SET status='dashboard_only' WHERE lead_id=?", (a["lead_id"],))
            stats["dashboard_only"] += 1
            continue
        if a["last_attempt_at"]:
            wait = timedelta(minutes=5 * 2 ** a["attempts"])
            if now < datetime.fromisoformat(a["last_attempt_at"]) + wait:
                continue
        errors = []
        for ch in channels:
            try:
                send(ch, "HOT AI advertising opportunity", a["body"])
            except Exception as exc:  # noqa: BLE001 - record per channel, keep going
                errors.append(f"{ch}: {exc}")
        attempts = a["attempts"] + 1
        if errors and len(errors) == len(channels):
            status = "failed" if attempts >= cfg["max_attempts"] else "retry"
            stats["failed"] += 1
        else:
            status = "sent"
            stats["sent"] += 1
        conn.execute("UPDATE alerts SET status=?, attempts=?, last_attempt_at=?, last_error=?, channels=? "
                     "WHERE lead_id=?", (status, attempts, now_iso(), "; ".join(errors) or None,
                                         ",".join(channels), a["lead_id"]))
    return stats
