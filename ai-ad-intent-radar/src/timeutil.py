from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

RECENCY_BANDS = [
    (2, "Immediate"),
    (4, "Fresh"),
    (12, "Active"),
    (24, "Recent"),
    (72, "Follow-up opportunity"),
    (168, "Secondary opportunity"),
]


def parse_ts(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc)
    text = str(value).replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def age_hours(published: datetime, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - parse_ts(published)).total_seconds() / 3600)


def recency_label(hours: float) -> str:
    for limit, label in RECENCY_BANDS:
        if hours < limit:
            return label
    return "Archive"


def to_ist(value) -> str:
    return parse_ts(value).astimezone(IST).strftime("%Y-%m-%d %H:%M IST")


def humanize_age(hours: float) -> str:
    if hours < 1:
        return f"{int(hours * 60)} min"
    if hours < 48:
        return f"{hours:.1f} h"
    return f"{hours / 24:.1f} days"
