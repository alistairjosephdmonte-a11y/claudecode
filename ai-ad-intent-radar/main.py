#!/usr/bin/env python3
"""AI Advertising Buyer Intent Radar - command line entry point."""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from radar import config, dashboard, reporting  # noqa: E402
from radar.db import Database  # noqa: E402
from radar.models import LeadStatus, utcnow  # noqa: E402
from radar.pipeline import Pipeline  # noqa: E402


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "level": record.levelname, "logger": record.name, "msg": record.getMessage(),
                           **({"exc": self.formatException(record.exc_info)} if record.exc_info else {})})


def setup_logging() -> None:
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(config.LOGS_DIR / "radar.log", encoding="utf-8")
    fh.setFormatter(JsonFormatter())
    sh = logging.StreamHandler()
    sh.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    root.handlers = [fh, sh]


STATUS_ALIASES = {s.value.lower(): s for s in LeadStatus} | {s.name.lower(): s for s in LeadStatus}
EVENT_FOR_STATUS = {LeadStatus.CONTACTED: "sent", LeadStatus.MEETING_BOOKED: "meeting",
                    LeadStatus.PROPOSAL_SENT: "proposal", LeadStatus.WON: "won", LeadStatus.LOST: "lost"}


def cmd_run(args, db: Database) -> None:
    pipe = Pipeline(db)
    summary = pipe.run(tier=args.tier, backfill=args.backfill)
    if args.verify:
        summary["verification"] = pipe.verify_open_leads()
    dashboard.build(db)
    print(json.dumps(summary, indent=2, default=str))


def cmd_report(args, db: Database) -> None:
    stamp = utcnow().astimezone(reporting.tz()).strftime("%Y-%m-%d")
    if args.kind == "weekly":
        text, name = reporting.weekly_report(db), f"weekly-{stamp}.md"
    elif args.kind == "evening":
        text, name = reporting.daily_report(db, "Evening pipeline update", hours=12), f"evening-{stamp}.md"
    else:
        text, name = reporting.daily_report(db), f"daily-{stamp}.md"
    path = reporting.write(name, text)
    if args.kind != "weekly":
        reporting.write("latest.md", text)
    dashboard.build(db)
    print(text if args.print else path)


def cmd_status(args, db: Database) -> None:
    status = STATUS_ALIASES.get(args.status.lower())
    if not status:
        sys.exit(f"Unknown status. Use one of: {', '.join(s.value for s in LeadStatus)}")
    db.set_status(args.lead_id, status, args.note)
    if status in EVENT_FOR_STATUS:
        db.log_outreach(args.lead_id, EVENT_FOR_STATUS[status], args.value, args.note)
    if status == LeadStatus.REPLIED:
        db.log_outreach(args.lead_id, "replied_positive" if not args.negative else "replied_negative", None, args.note)
    if status == LeadStatus.WON and args.value is not None:
        lead = db.get_lead(args.lead_id)
        lead.contract_value, lead.outcome = args.value, "won"
        db.save_lead(lead)
    dashboard.build(db)
    print(f"{args.lead_id} -> {status.value}")


def cmd_approve(args, db: Database, approve: bool) -> None:
    lead = db.get_lead(args.lead_id)
    if not lead:
        sys.exit("Lead not found")
    if approve and "[ADD VERIFIED PORTFOLIO LINK]" in (lead.outreach_draft or ""):
        print("Warning: the draft still contains the portfolio placeholder - add a verified link before sending.")
    db.set_status(args.lead_id, LeadStatus.APPROVED if approve else LeadStatus.REJECTED, args.note)
    dashboard.build(db)
    print(f"{args.lead_id} {'approved (send it yourself; nothing is sent automatically)' if approve else 'rejected'}")


def cmd_show(args, db: Database) -> None:
    lead = db.get_lead(args.lead_id)
    print(lead.model_dump_json(indent=2) if lead else "Lead not found")


def cmd_export(args, db: Database) -> None:
    leads = db.all_leads()
    if not args.all:
        leads = [l for l in leads if l.status not in (LeadStatus.EXCLUDED,)]
    path = reporting.write(args.out, reporting.export_csv(leads))
    print(path)


def cmd_sources(args, db: Database) -> None:
    for name, cfg in config.load("sources").items():
        if name == "unavailable":
            for u in cfg:
                print(f"- {u['name']}: NOT CONNECTED ({u['reason']})")
            continue
        state = db.get_state(name)
        last = db.conn.execute("SELECT ok, note, started_at FROM runs WHERE source=? ORDER BY id DESC LIMIT 1",
                               (name,)).fetchone()
        result = "never run" if not last else ("OK" if last["ok"] else f"FAILED: {last['note']}")
        print(f"- {name} [{cfg.get('tier')}] last={state.get('_last_run_at')} -> {result}")
        for sub, info in state.get("community_status", {}).items():
            print(f"    r/{sub}: {'active' if info['active'] else 'removed'} ({info['reason']})")


def cmd_serve(args, db: Database) -> None:
    """Simple in-process scheduler for a VPS/local box (GitHub Actions uses cron instead)."""
    sched = config.load("schedules")
    hi, sec = sched["high_intent_minutes"] * 60, sched["secondary_hours"] * 3600
    last_hi = last_sec = 0.0
    while True:
        now = time.time()
        if now - last_hi >= hi:
            Pipeline(Database()).run(tier="high")
            last_hi = now
        if now - last_sec >= sec:
            Pipeline(Database()).run(tier="secondary")
            last_sec = now
        local_now = utcnow().astimezone(reporting.tz())
        hm = local_now.strftime("%H:%M")
        if hm == sched["daily_report_local"]:
            reporting.write(f"daily-{local_now:%Y-%m-%d}.md", reporting.daily_report(Database()))
        if hm == sched["evening_update_local"]:
            reporting.write(f"evening-{local_now:%Y-%m-%d}.md", reporting.daily_report(Database(), "Evening pipeline update", 12))
        if local_now.strftime("%a %H:%M") == sched["weekly_report_local"]:
            reporting.write(f"weekly-{local_now:%Y-%m-%d}.md", reporting.weekly_report(Database()))
        dashboard.build(Database())
        time.sleep(60)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="collect, qualify and store leads")
    r.add_argument("--tier", choices=["high", "secondary", "all"], default="all")
    r.add_argument("--backfill", action="store_true", help="re-scan the full backfill window (7 days)")
    r.add_argument("--verify", action="store_true", help="re-check open leads are still live")
    rep = sub.add_parser("report", help="write a report to reports/")
    rep.add_argument("kind", choices=["daily", "evening", "weekly"])
    rep.add_argument("--print", action="store_true")
    sub.add_parser("dashboard", help="rebuild dashboard/index.html")
    for name, helptext in (("approve", "approve an outreach draft"), ("reject", "reject a lead")):
        a = sub.add_parser(name, help=helptext)
        a.add_argument("lead_id")
        a.add_argument("--note")
    st = sub.add_parser("status", help="move a lead through the pipeline")
    st.add_argument("lead_id")
    st.add_argument("status")
    st.add_argument("--note")
    st.add_argument("--value", type=float, help="contract value (Won) - confirmed revenue only")
    st.add_argument("--negative", action="store_true", help="with Replied: the reply was negative")
    sh = sub.add_parser("show", help="print one lead")
    sh.add_argument("lead_id")
    ex = sub.add_parser("export", help="export leads to CSV")
    ex.add_argument("--out", default="leads.csv")
    ex.add_argument("--all", action="store_true", help="include excluded leads")
    sub.add_parser("sources", help="show source health and community validation")
    sub.add_parser("serve", help="run continuously with a built-in scheduler")
    args = p.parse_args()

    setup_logging()
    db = Database()
    {"run": cmd_run, "report": cmd_report, "status": cmd_status, "show": cmd_show, "export": cmd_export,
     "sources": cmd_sources, "serve": cmd_serve,
     "dashboard": lambda a, d: print(dashboard.build(d)),
     "approve": lambda a, d: cmd_approve(a, d, True),
     "reject": lambda a, d: cmd_approve(a, d, False)}[args.cmd](args, db)


if __name__ == "__main__":
    main()
