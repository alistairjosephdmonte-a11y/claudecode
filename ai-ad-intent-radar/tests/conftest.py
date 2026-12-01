import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar import config  # noqa: E402
from radar.db import Database  # noqa: E402
from radar.models import RawPost  # noqa: E402

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")
    return Database(tmp_path / "test.db")


@pytest.fixture
def make_post():
    counter = {"n": 0}

    def _make(title="", body="", hours_old=1.0, platform="reddit", source="r/forhire", kind="post", **kw):
        counter["n"] += 1
        pid = kw.pop("post_id", f"t3_{counter['n']}")
        return RawPost(platform=platform, source=source, post_id=pid,
                       url=kw.pop("url", f"https://www.reddit.com/r/x/comments/{pid}/"),
                       title=title, body=body, author="someone",
                       published_at=NOW - timedelta(hours=hours_old), query="test", kind=kind, **kw)
    return _make
