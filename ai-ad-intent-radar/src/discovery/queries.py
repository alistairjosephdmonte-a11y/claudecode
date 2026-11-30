"""Turn the conceptual search library into each platform's own query syntax."""
from __future__ import annotations

from src.config import learned_keywords, load


def _or(terms: list[str]) -> str:
    return "(" + " OR ".join(f'"{t}"' if " " in t else t for t in terms) + ")"


def reddit_queries() -> list[str]:
    """Reddit search supports quoted phrases, OR, AND and parentheses (max ~512 chars)."""
    q = load("search_queries")
    it, sk = q["intent_terms"], q["service_keywords"]
    core = sk["core"]
    d2c = sk["d2c_context"]
    ad_needs = ["video ads", "product videos", "UGC ads", "ad creatives", "product commercial", "TikTok ads"]
    out = [
        f"{_or(it['direct'])} AND {_or(ad_needs)} AND {_or(d2c)}",
        f"{_or(it['direct'])} AND {_or(ad_needs)}",
        f"{_or(it['recommendation'])} AND {_or(ad_needs + ['UGC creator'])}",
        f"{_or(it['direct'] + it['recommendation'])} AND {_or(core)}",
        f"{_or(it['outsourcing'])} AND {_or(['video ads', 'UGC', 'ad creatives', 'AI video'])}",
        f"{_or(it['urgent'])} AND {_or(ad_needs)}",
        f"{_or(['hiring', 'looking for', 'need'])} AND {_or(sk['tools'])} AND {_or(['ads', 'product'])}",
        '"[hiring]" AND (UGC OR "video ads" OR "product video" OR "ad creatives")',
    ]
    learned = learned_keywords()
    if learned:
        out.append(f"{_or(it['direct'])} AND {_or(learned[:10])}")
    return [s[:512] for s in out]


def fulltext_queries() -> list[str]:
    """For HN Algolia and Bluesky: plain phrases (both match all words; no OR support)."""
    q = load("search_queries")
    out = list(q["phrases"])
    out += [f"hiring {k}" for k in q["service_keywords"]["core"][:6]]
    out += [f"need {t} ads" for t in q["service_keywords"]["tools"]]
    out += [f"looking for {t}" for t in learned_keywords()[:10]]
    seen, uniq = set(), []
    for s in out:
        if s.lower() not in seen:
            seen.add(s.lower())
            uniq.append(s)
    return uniq
