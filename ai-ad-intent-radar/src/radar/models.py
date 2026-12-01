from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class LeadStatus(str, Enum):
    DISCOVERED = "Discovered"
    QUALIFIED = "Qualified"
    AWAITING_APPROVAL = "Awaiting approval"
    APPROVED = "Approved"
    CONTACTED = "Contacted"
    REPLIED = "Replied"
    MEETING_BOOKED = "Meeting booked"
    PROPOSAL_SENT = "Proposal sent"
    NEGOTIATION = "Negotiation"
    WON = "Won"
    LOST = "Lost"
    REJECTED = "Rejected"
    EXCLUDED = "Excluded"
    ARCHIVED = "Archived"


class RawPost(BaseModel):
    """One public post/comment/listing as returned by a collector. Untrusted content."""

    platform: str
    source: str                      # community / board / thread
    post_id: str                     # platform-native identifier
    url: str
    title: str = ""
    body: str = ""
    author: Optional[str] = None
    published_at: datetime
    query: str = ""                  # the search that surfaced it
    kind: str = "post"               # post | comment | job
    company: Optional[str] = None    # only when the platform states it (job boards)
    company_url: Optional[str] = None
    location: Optional[str] = None
    apply_url: Optional[str] = None
    extra: dict = Field(default_factory=dict)


class Lead(BaseModel):
    lead_id: str
    platform: str
    source: str
    title: str
    url: str
    published_at: datetime
    discovered_at: datetime
    post_age_hours: float
    recency_class: str
    business_name: Optional[str] = None
    business_website: Optional[str] = None
    author_handle: Optional[str] = None
    professional_role: Optional[str] = None
    country: Optional[str] = None
    industry: Optional[str] = None
    service_requirement: Optional[str] = None
    excerpt: str = ""
    summary: Optional[str] = None
    budget_text: Optional[str] = None
    budget_amount: Optional[float] = None
    currency: Optional[str] = None
    budget_usd: Optional[float] = None
    deadline: Optional[str] = None
    engagement: str = "unknown"         # recurring | one-time | unknown
    intent_category: str = "general"
    score: int = 0
    score_breakdown: dict = Field(default_factory=dict)
    priority: str = "REJECT"
    confidence: str = "low"
    exclusion_reason: Optional[str] = None
    portfolio_match: Optional[str] = None
    outreach_channel: Optional[str] = None
    contact_status: str = "unavailable"
    outreach_draft: Optional[str] = None
    status: LeadStatus = LeadStatus.DISCOVERED
    owner: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    next_follow_up: Optional[str] = None
    outcome: Optional[str] = None
    contract_value: Optional[float] = None
    query: str = ""
    kind: str = "post"
    sources: list[dict] = Field(default_factory=list)   # all consolidated source links
    content_hash: str = ""
    llm_checked: bool = False
