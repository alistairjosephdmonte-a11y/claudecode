"""Alert delivery. Channels are enabled by environment variables; the dashboard/alerts file
channel is always on so no alert is lost when an external channel fails."""
from __future__ import annotations

import json
import logging
import os
import smtplib
import urllib.request
from email.message import EmailMessage

from . import config
from .db import Database
from .models import Lead

log = logging.getLogger("radar.notify")


def format_alert(lead: Lead) -> str:
    return "\n".join([
        "HOT AI ADVERTISING OPPORTUNITY",
        f"Lead score: {lead.score} ({lead.priority})",
        f"Published: {lead.published_at.isoformat()} ({lead.post_age_hours:.1f}h ago)",
        f"Discovered: {lead.discovered_at.isoformat()}",
        f"Platform: {lead.platform} / {lead.source}",
        f"Company: {lead.business_name or 'unknown'}",
        f"Requirement: {lead.summary or lead.service_requirement}",
        f"Budget: {lead.budget_text or 'undisclosed'}",
        f"Deadline: {lead.deadline or 'not stated'}",
        f"Why it qualifies: {json.dumps(lead.score_breakdown)}",
        f"Original source: {lead.url}",
        f"Recommended portfolio: {lead.portfolio_match or 'n/a'}",
        f"Suggested outreach:\n{lead.outreach_draft or 'n/a'}",
        f"Contact method: {lead.outreach_channel or 'unavailable'}",
    ])


def _post_json(url: str, payload: dict) -> None:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"HTTP {resp.status}")


def channels() -> dict:
    out = {}
    if os.environ.get("SLACK_WEBHOOK_URL"):
        out["slack"] = lambda text: _post_json(os.environ["SLACK_WEBHOOK_URL"], {"text": text})
    if os.environ.get("DISCORD_WEBHOOK_URL"):
        out["discord"] = lambda text: _post_json(os.environ["DISCORD_WEBHOOK_URL"], {"content": text[:1990]})
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
        out["telegram"] = lambda text: _post_json(url, {"chat_id": os.environ["TELEGRAM_CHAT_ID"],
                                                        "text": text[:4000], "disable_web_page_preview": True})
    if os.environ.get("SMTP_HOST") and os.environ.get("ALERT_EMAIL_TO"):
        def send_email(text: str) -> None:
            msg = EmailMessage()
            msg["Subject"] = text.splitlines()[0] + " - " + text.splitlines()[1]
            msg["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", "radar@localhost"))
            msg["To"] = os.environ["ALERT_EMAIL_TO"]
            msg.set_content(text)
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587)), timeout=30) as s:
                s.starttls()
                if os.environ.get("SMTP_USER"):
                    s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
                s.send_message(msg)
        out["email"] = send_email
    return out


def write_dashboard_alert(text: str) -> None:
    path = config.REPORTS_DIR / "alerts.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("\n---\n" + text + "\n")


def deliver_pending(db: Database) -> dict:
    """Try every pending alert on every configured channel; retries happen on later runs."""
    chans = channels()
    stats = {"delivered": 0, "failed": 0, "channels": sorted(chans) or ["dashboard only"]}
    for row in db.pending_alerts():
        text = row["payload"]
        done = set(json.loads(row["delivered_channels"]))
        if "dashboard" not in done:
            write_dashboard_alert(text)
            done.add("dashboard")
        errors = []
        for name, send in chans.items():
            if name in done:
                continue
            try:
                send(text)
                done.add(name)
            except Exception as exc:  # noqa: BLE001 - any delivery failure is retried later
                errors.append(f"{name}: {exc}")
                log.warning("alert delivery via %s failed: %s", name, exc)
        complete = all(n in done for n in chans)
        db.update_alert(row["lead_id"], sorted(done), complete, "; ".join(errors) or None)
        stats["delivered" if complete else "failed"] += 1
    return stats
