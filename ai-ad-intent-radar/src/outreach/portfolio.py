from __future__ import annotations

from src.config import load

CATEGORY_FOR_INDUSTRY = {
    "food_beverage": "food_beverage", "home_decor": "home_decor", "automotive": "automotive",
    "fashion": "fashion", "beauty": "beauty", "ecommerce": "ecommerce", "agency": "agency",
    "saas": "saas", "health_wellness": "ecommerce", "gaming": "social", "education": "saas",
    "finance": "saas",
}


def category_for(industry: str | None, buyer_type: str, text: str) -> str:
    if buyer_type == "agency":
        return "agency"
    if industry in CATEGORY_FOR_INDUSTRY:
        return CATEGORY_FOR_INDUSTRY[industry]
    low = text.lower()
    if any(w in low for w in ("tiktok", "reels", "shorts", "social media", "ugc")):
        return "social"
    return "general"


def match(industry: str | None, buyer_type: str, text: str) -> dict:
    """Best approved portfolio item, or a creative direction when none is approved."""
    cfg = load("portfolio")
    category = category_for(industry, buyer_type, text)
    approved = [i for i in cfg.get("items") or [] if i.get("permission_for_outreach") and i.get("url")]
    for item in approved:
        if category in (item.get("matches") or []) or item.get("industry") == category:
            return {"category": category, "name": item["name"], "url": item["url"], "is_portfolio": True}
    direction = cfg["creative_directions"].get(category, cfg["creative_directions"]["general"])
    return {"category": category, "name": direction, "url": None, "is_portfolio": False}
