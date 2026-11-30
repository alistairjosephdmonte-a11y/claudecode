from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RawPost(BaseModel):
    """One public post or comment exactly as a collector fetched it (untrusted text)."""

    platform: str
    source: str  # community / thread / feed
    post_id: str  # platform-specific id, unique within platform
    url: str
    title: str = ""
    body: str = ""
    author: Optional[str] = None
    published_at: datetime
    query: Optional[str] = None
    kind: str = "post"  # post | comment
    parent_title: Optional[str] = None
    extra: dict = Field(default_factory=dict)

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.body}".strip()


class Qualification(BaseModel):
    intent_category: str  # hiring | recommendation | outsourcing | problem | general
    service_category: str  # ai_advertising | ai_video | video_ai_suitable | adjacent_creative | unrelated
    strategic_fit: str  # agency_recurring | multiple_deliverables | one_time | unclear
    excluded: bool = False
    exclusion_reason: Optional[str] = None
    requirement: Optional[str] = None
    summary: Optional[str] = None
    budget_amount: Optional[float] = None
    budget_currency: Optional[str] = None
    budget_text: Optional[str] = None
    deadline: Optional[str] = None
    recurring: Optional[str] = None  # recurring | one-time | unknown
    industry: Optional[str] = None
    country: Optional[str] = None
    business_name: Optional[str] = None
    business_website: Optional[str] = None
    role: Optional[str] = None
    buyer_type: str = "unknown"  # agency | brand | unknown
    confidence: str = "low"  # low | medium | high
    method: str = "rules"  # rules | rules+llm
    contact_email: Optional[str] = None
    do_not_contact: bool = False
    d2c: bool = False  # D2C / e-commerce context stated in the post


class ScoreBreakdown(BaseModel):
    buying_intent: int
    service_relevance: int
    recency: int
    commercial_potential: int
    strategic_fit: int

    @property
    def total(self) -> int:
        return (self.buying_intent + self.service_relevance + self.recency
                + self.commercial_potential + self.strategic_fit)
