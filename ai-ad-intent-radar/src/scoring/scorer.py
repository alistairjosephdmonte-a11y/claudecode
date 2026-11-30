from __future__ import annotations

from datetime import datetime

from src.config import load
from src.models import Qualification, ScoreBreakdown
from src.timeutil import age_hours


def score(q: Qualification, published_at: datetime, now: datetime | None = None,
          cfg: dict | None = None) -> ScoreBreakdown:
    cfg = cfg or load("scoring")
    hours = age_hours(published_at, now)
    recency = next(b["points"] for b in cfg["recency"] if b["max_hours"] is None or hours < b["max_hours"])

    if q.budget_amount is None:
        commercial = cfg["commercial_potential"]["undisclosed"]
    else:
        usd = q.budget_amount * cfg["fx_to_usd"].get(q.budget_currency or "USD", 1.0)
        commercial = next(b["points"] for b in cfg["commercial_potential"]["tiers"] if usd >= b["min_usd"])

    return ScoreBreakdown(
        buying_intent=cfg["buying_intent"][q.intent_category],
        service_relevance=cfg["service_relevance"][q.service_category],
        recency=recency,
        commercial_potential=commercial,
        strategic_fit=cfg["strategic_fit"][q.strategic_fit],
    )


def classify_score(total: int, cfg: dict | None = None) -> str:
    cfg = cfg or load("scoring")
    for label, floor in sorted(cfg["classification"].items(), key=lambda kv: -kv[1]):
        if total >= floor:
            return label
    return "REJECT"


def final_priority(q: Qualification, breakdown: ScoreBreakdown, cfg: dict | None = None) -> str:
    """Score bands, with evidence overriding a high number."""
    if q.excluded:
        return "REJECT"
    if q.intent_category == "general" or q.service_category == "unrelated":
        return "REJECT"  # no buying signal tied to a relevant service
    label = classify_score(breakdown.total, cfg)
    if q.intent_category == "problem" and label in ("HOT", "HIGH PRIORITY"):
        label = "QUALIFIED"  # indirect signals are never treated as confirmed hiring intent
    cfg = cfg or load("scoring")
    if cfg.get("focus", {}).get("d2c_only") and not q.d2c and label in ("HOT", "HIGH PRIORITY", "QUALIFIED"):
        label = "NURTURE"  # relevant service, but no D2C / e-commerce context
    return label
