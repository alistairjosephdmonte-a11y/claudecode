from __future__ import annotations

from datetime import datetime

from . import config
from .qualify import Signals


def age_hours(published_at: datetime, now: datetime) -> float:
    return max(0.0, (now - published_at).total_seconds() / 3600)


def recency_points(hours: float, scoring: dict) -> int:
    for band in scoring["recency"]:
        if hours < band["max_hours"]:
            return band["points"]
    return 0


def recency_class(hours: float, scoring: dict) -> str:
    for band in scoring["recency_classes"]:
        if hours < band["max_hours"]:
            return band["label"]
    return "Archive"


def commercial_points(s: Signals, scoring: dict) -> int:
    c = scoring["commercial_potential"]
    # Hourly rates and annual salaries are not project budgets: treat the total as undisclosed.
    if s.budget_period == "hourly" and s.budget_usd is not None and s.budget_usd < c.get("hourly_low_usd", 20):
        return c["below_1000"]   # a very low hourly rate signals a low-value engagement
    if s.budget_usd is None or s.budget_period in ("hourly", "annual", "unbanded"):
        return c["undisclosed"]
    usd = s.budget_usd
    if usd >= 10_000:
        return c["gte_10000"]
    if usd >= 3_000:
        return c["gte_3000"]
    if usd >= 1_000:
        return c["gte_1000"]
    return c["below_1000"]


def priority(score: int, scoring: dict) -> str:
    for band in scoring["priority_bands"]:
        if score >= band["min"]:
            return band["label"]
    return "REJECT"


def score(s: Signals, published_at: datetime, now: datetime, scoring: dict | None = None) -> tuple[int, dict]:
    scoring = scoring or config.load("scoring")
    hours = age_hours(published_at, now)
    breakdown = {
        "buying_intent": s.intent_points,
        "service_relevance": s.relevance_points,
        "recency": recency_points(hours, scoring),
        "commercial_potential": commercial_points(s, scoring),
        "strategic_fit": s.fit_points,
    }
    # No buying signal or no relevance at all means the post cannot be an opportunity,
    # whatever the other components add up to.
    if s.intent_points == 0 or s.relevance_points == 0:
        breakdown["gate"] = "no buying intent" if s.intent_points == 0 else "no service relevance"
        return min(sum(v for v in breakdown.values() if isinstance(v, int)), 29), breakdown
    total = sum(v for v in breakdown.values() if isinstance(v, int))
    gate = scoring.get("relevance_gate") or {}
    if gate.get("enabled") and s.relevance_points < gate["min_relevance_points"] and total > gate["max_score"]:
        breakdown["cap"] = "adjacent service only - not AI/video production"
        total = gate["max_score"]
    cap = scoring.get("low_budget_cap") or {}
    low_fixed = s.budget_period is None and s.budget_usd is not None and s.budget_usd < cap.get("below_usd", 0)
    low_hourly = s.budget_period == "hourly" and s.budget_usd is not None and s.budget_usd < cap.get("hourly_below_usd", 0)
    if cap.get("enabled") and (low_fixed or low_hourly) and total > cap["max_score"]:
        breakdown["cap"] = f"budget below premium threshold ({s.budget_text})"
        total = cap["max_score"]
    return total, breakdown
