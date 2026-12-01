from __future__ import annotations

import hashlib
import re
from typing import Iterable, Optional
from urllib.parse import urlsplit, urlunsplit

from .models import Lead, RawPost

WORD = re.compile(r"[a-z0-9]+")


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    for prefix in ("www.", "old.", "new.", "np.", "m."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    path = parts.path.rstrip("/") or "/"
    query = parts.query if host == "news.ycombinator.com" else ""   # HN ids live in the query
    return urlunsplit(("https", host, path, query, ""))


def post_key(post: RawPost) -> str:
    return f"{post.platform}:{post.post_id}"


def normalise_title(title: str) -> str:
    t = re.sub(r"\[(hiring|task|for hire)\]", "", title.lower())
    return " ".join(WORD.findall(t))


def content_hash(post: RawPost) -> str:
    words = WORD.findall(f"{post.title} {post.body}".lower())
    return hashlib.sha1(" ".join(words[:120]).encode()).hexdigest()


def shingles(text: str, n: int = 3) -> set[str]:
    words = WORD.findall(text.lower())
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def similarity(a: str, b: str) -> float:
    sa, sb = shingles(a), shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def find_duplicate(post: RawPost, candidates: Iterable[Lead], threshold: float,
                   texts: dict[str, str]) -> Optional[Lead]:
    """Cross-post / repost detection by content similarity against recent leads."""
    body = f"{post.title} {post.body}"
    if len(WORD.findall(body)) < 12:
        return None   # too short to compare reliably
    for lead in candidates:
        other = texts.get(lead.lead_id, "")
        if other and similarity(body, other) >= threshold:
            return lead
    return None
