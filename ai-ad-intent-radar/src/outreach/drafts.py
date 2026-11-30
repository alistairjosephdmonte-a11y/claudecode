"""Outreach drafts for HOT and HIGH PRIORITY leads. Drafts are never sent automatically:
they go to the approval queue (outreach_status = 'awaiting_approval')."""
from __future__ import annotations

import re

from src.collectors.reddit import restricted_communities

FREEMAIL = ("gmail.", "yahoo.", "hotmail.", "outlook.", "proton", "icloud.", "aol.", "live.")


def _short_requirement(requirement: str | None, title: str) -> str:
    text = (requirement or title or "your project").strip()
    text = re.sub(r"^(comment on:|\[hiring\]|hiring:?)\s*", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).rstrip(".!?")
    words = text.split()
    if len(words) > 14:
        text = " ".join(words[:14]) + "..."
    return text


def greeting(platform: str, author: str | None) -> str:
    if not author:
        return "Hi there"
    if platform == "reddit":
        return f"Hi u/{author}"
    if platform == "bluesky":
        return f"Hi @{author}"
    return f"Hi {author}"


def draft(lead: dict, portfolio: dict) -> str:
    req = _short_requirement(lead.get("requirement"), lead.get("title", ""))
    hello = greeting(lead["platform"], lead.get("author"))
    if portfolio.get("is_portfolio"):
        example = f"Here's a relevant example: {portfolio['url']}"
    else:
        example = f"Happy to sketch a creative direction for it, for example: {portfolio['name'].lower()}."
    urgent = bool(lead.get("deadline"))
    if lead.get("buyer_type") == "agency":
        body = (f"{hello}, noticed you're looking for help with: \"{req}\". "
                "We work as a production extension for agencies, delivering cinematic AI commercials, "
                f"product films and performance creatives under your brand. {example} "
                "Would you be open to a short call about a white-label setup?")
    elif urgent:
        body = (f"{hello}, just saw your post: \"{req}\". "
                "That's directly in line with the AI commercial work we produce. "
                f"{example} If it's still open, happy to talk scope, timeline and production options today.")
    else:
        body = (f"{hello}, saw your post: \"{req}\". "
                "We make AI-produced product videos and ads for D2C brands: product-led spots, UGC-style "
                f"variations and different hooks for Meta and TikTok, without a shoot. {example} "
                "Happy to share a couple of creative directions if you're still choosing someone.")
    return body


def contact_plan(lead: dict, email: str | None, do_not_contact: bool) -> tuple[str, str, str]:
    """Returns (contact_method, contact_status, recommended_channel)."""
    if do_not_contact:
        return "none", "do not contact (poster asked)", "do not contact"
    platform, source = lead["platform"], (lead.get("source") or "")
    if email:
        kind = "email supplied in post"
        if any(f in email.lower() for f in FREEMAIL):
            kind += " (personal domain: use only if clearly meant for applications)"
        return f"{kind}: {email}", "available", "email (address given in the post)"
    if platform == "reddit":
        community = source.removeprefix("r/").lower()
        if community in restricted_communities():
            return "Reddit public reply", "available (check rules)", f"public reply only, after checking {source} rules"
        return "Reddit reply or DM", "available", f"Reddit DM or reply (check {source} rules first)"
    if platform == "hackernews":
        return "HN reply (no DMs on HN)", "limited", "reply on HN, or contact details in their profile if listed"
    if platform == "bluesky":
        return "Bluesky reply", "available", "Bluesky reply"
    return "unknown", "unavailable", "none"
