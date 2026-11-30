"""AI Advertising Buyer Intent Radar - command line entry point.

    python main.py collect [--tier high|secondary|all] [--backfill-days 7]
    python main.py report daily|evening|weekly [--notify]
    python main.py verify
    python main.py requalify
    python main.py alerts
    python main.py export [--out leads.csv]
    python main.py status
    python main.py set-status LEAD_ID STATUS [--note TEXT]
    python main.py approve LEAD_ID
    python main.py validate-subreddits
    python main.py test-notify
    python main.py dashboard
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from src.config import LOGS_DIR, ROOT, load_dotenv


def setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter('{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":%(message)r}')
    file_handler = logging.FileHandler(LOGS_DIR / "radar.log")
    file_handler.setFormatter(fmt)
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(fmt)
    logging.basicConfig(level=os.environ.get("RADAR_LOG_LEVEL", "INFO"), handlers=[file_handler, stream])
    logging.getLogger("httpx").setLevel(logging.WARNING)


def main(argv=None) -> int:
    load_dotenv()
    setup_logging()
    p = argparse.ArgumentParser(description="AI Advertising Buyer Intent Radar")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--tier", default="high", choices=["high", "secondary", "all"])
    c.add_argument("--backfill-days", type=float, default=None)
    c.add_argument("--trigger", default="manual")
    r = sub.add_parser("report")
    r.add_argument("kind", choices=["daily", "evening", "weekly"])
    r.add_argument("--notify", action="store_true", help="also send the report to configured channels")
    sub.add_parser("verify")
    sub.add_parser("requalify", help="re-apply current rules to stored leads")
    sub.add_parser("alerts")
    e = sub.add_parser("export")
    e.add_argument("--out", default="leads.csv")
    sub.add_parser("status")
    s = sub.add_parser("set-status")
    s.add_argument("lead_id")
    s.add_argument("status")
    s.add_argument("--note")
    a = sub.add_parser("approve")
    a.add_argument("lead_id")
    sub.add_parser("validate-subreddits")
    sub.add_parser("test-notify")
    sub.add_parser("dashboard")
    args = p.parse_args(argv)

    from src.database import db

    if args.cmd == "collect":
        from src.pipeline import run_collect
        print(json.dumps(run_collect(args.tier, args.backfill_days, args.trigger), indent=2))
    elif args.cmd == "report":
        from src.reporting import reports
        with db.session() as conn:
            text = {"daily": reports.daily, "evening": reports.evening, "weekly": reports.weekly}[args.kind](conn)
        path = reports.write(args.kind, text)
        print(text)
        print(f"\nSaved: {path}", file=sys.stderr)
        if args.notify:
            from src.notifications import notify
            for ch in notify.configured_channels():
                notify.send(ch, f"AI ad intent radar: {args.kind} report", text[:3800])
        summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_file:
            Path(summary_file).write_text(text)
    elif args.cmd == "verify":
        from src.enrichment.verify import verify_open
        with db.session() as conn:
            print(json.dumps(verify_open(conn), indent=2))
    elif args.cmd == "requalify":
        from src.pipeline import requalify
        with db.session() as conn:
            print(json.dumps(requalify(conn), indent=2))
    elif args.cmd == "alerts":
        from src.notifications import notify
        with db.session() as conn:
            print(json.dumps({"queued": notify.queue_alerts(conn), **notify.deliver_pending(conn)}, indent=2))
    elif args.cmd == "export":
        from src.reporting.reports import export_csv
        with db.session() as conn:
            Path(args.out).write_text(export_csv(conn))
        print(f"Wrote {args.out}")
    elif args.cmd == "status":
        with db.session() as conn:
            q = lambda sql: conn.execute(sql).fetchall()  # noqa: E731
            print("Leads by priority:", {r[0]: r[1] for r in q("SELECT priority, COUNT(*) FROM leads GROUP BY 1")})
            print("Posts analysed:", q("SELECT COUNT(*) FROM seen_posts")[0][0])
            print("Last runs:")
            for r in q("SELECT started_at, mode, trigger, status FROM runs ORDER BY started_at DESC LIMIT 5"):
                print("  ", dict(r))
            print("Last source results:")
            for r in q("SELECT source, status, posts_fetched, leads_added, error, started_at FROM source_runs "
                       "ORDER BY started_at DESC LIMIT 6"):
                print("  ", dict(r))
    elif args.cmd == "set-status":
        with db.session() as conn:
            db.set_status(conn, args.lead_id, args.status, args.note)
        print(f"{args.lead_id} -> {args.status}")
    elif args.cmd == "approve":
        with db.session() as conn:
            db.set_status(conn, args.lead_id, "Approved", "draft approved")
        print(f"{args.lead_id} approved. Nothing was sent: send it yourself via the recommended channel.")
    elif args.cmd == "validate-subreddits":
        from src.collectors.reddit import RedditCollector
        from src.config import load
        print(json.dumps(RedditCollector(load("sources")["reddit"]).validate_subreddits(), indent=2))
    elif args.cmd == "test-notify":
        from src.notifications import notify
        channels = notify.configured_channels()
        if not channels:
            print("No notification channel configured (see .env.example). Alerts stay in the dashboard.")
            return 1
        for ch in channels:
            try:
                notify.send(ch, "AI ad intent radar: test", "Test notification. Delivery works.")
                print(f"{ch}: sent")
            except Exception as exc:  # noqa: BLE001
                print(f"{ch}: FAILED - {exc}")
    elif args.cmd == "dashboard":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "dashboard" / "app.py")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
