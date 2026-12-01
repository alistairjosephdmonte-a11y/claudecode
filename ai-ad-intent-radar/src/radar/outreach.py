"""Portfolio matching and outreach drafts. Drafts are never sent automatically."""
from __future__ import annotations

import re
from typing import Optional

from . import config
from .models import Lead

PLACEHOLDER = "[ADD VERIFIED PORTFOLIO LINK]"


def match_portfolio(lead: Lead, portfolio: dict | None = None) -> tuple[Optional[dict], str]:
    """Return (item, note). Item is None when nothing fits; note then holds a creative direction."""
    portfolio = portfolio or config.load("portfolio")
    # Match on what the buyer wrote (title + excerpt); the inferred industry only breaks ties.
    text = f"{lead.title} {lead.excerpt}".lower()
    best, best_hits = None, 0.0
    for item in portfolio.get("items", []):
        terms = item.get("industry", []) + item.get("product_category", [])
        hits = sum(1 for t in terms if re.search(rf"\b{re.escape(t.lower())}\b", text))
        if hits and lead.industry and lead.industry.lower() in [t.lower() for t in item.get("industry", [])]:
            hits += 0.5
        if hits > best_hits:
            best, best_hits = item, hits
    if best:
        return best, best["name"]
    directions = portfolio.get("fallback_directions", {})
    for key in ("automotive", "fashion", "food", "saas", "agency"):
        if key in text or (key == "food" and "beverage" in text) or (key == "agency" and lead.engagement == "recurring" and "agency" in text):
            return None, f"No matching portfolio piece - suggest: {directions[key]}"
    return None, f"No matching portfolio piece - suggest: {directions.get('default', '')}"


def portfolio_link(item: Optional[dict]) -> str:
    if item and item.get("permission_to_use") and item.get("public_url"):
        return item["public_url"]
    return PLACEHOLDER


def recommended_channel(lead: Lead) -> tuple[str, str]:
    """(channel, contact_status). Only public, platform-appropriate business channels."""
    if lead.kind == "project":
        return "Bid on the project through Freelancer.com (the platform's official route)", "available"
    if lead.kind == "job":
        return "Apply via the listing's official application link", "available"
    if lead.platform == "reddit":
        return "Reply on the Reddit thread or send a Reddit message (check subreddit rules first)", "platform-native"
    if lead.platform == "hackernews":
        return "Reply on the HN thread, or use the contact the poster listed", "platform-native"
    return "Unavailable - no public business channel", "unavailable"


def _requirement_phrase(lead: Lead) -> str:
    t = re.sub(r"^\[(hiring|task)\]\s*", "", lead.title, flags=re.I).strip()
    t = re.sub(r"^comment on:\s*", "", t, flags=re.I)
    return t[:90] if t else (lead.service_requirement or "your video requirement")


def draft(lead: Lead, item: Optional[dict]) -> str:
    link = portfolio_link(item)
    req = _requirement_phrase(lead)
    agency = lead.engagement == "recurring" and re.search(r"agency|client", f"{lead.title} {lead.excerpt}", re.I)
    urgent = lead.deadline and re.search(r"asap|urgent|immediately|this week|within|by ", lead.deadline, re.I)

    if agency:
        body = (
            f"Hi, noticed you're looking for production support: \"{req}\".\n\n"
            "We work as a white-label production extension for agencies, delivering cinematic AI "
            "commercials, product films and performance creatives under your brand.\n\n"
            f"Here's a relevant example: {link}\n\n"
            "Happy to talk through a pilot project if you're still exploring partners."
        )
    elif urgent:
        body = (
            f"Hi, just saw your post: \"{req}\".\n\n"
            "This lines up directly with the AI commercial work we produce, and we can move on short timelines.\n\n"
            f"Here's a relevant example: {link}\n\n"
            "If it's still open, happy to discuss scope, timing and production options."
        )
    else:
        body = (
            f"Hi, saw your post: \"{req}\".\n\n"
            "We specialise in cinematic AI advertising: product films, brand spots and social-first ads "
            "that hold up commercially.\n\n"
            f"Here's a relevant example: {link}\n\n"
            "Happy to share a couple of creative directions if you're still choosing a production partner."
        )
    if lead.kind == "job" and lead.intent_category == "in_house_hiring":
        body += "\n\n(While you hire in-house, we can cover production as an interim partner.)"
    return body
