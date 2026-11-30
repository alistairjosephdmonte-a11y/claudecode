from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

SIMILARITY_THRESHOLD = 0.6


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.").removeprefix("old.").removeprefix("new.")
    path = parts.path.rstrip("/")
    query = parts.query if host.endswith("ycombinator.com") else ""  # HN ids live in the query
    return urlunsplit(("https", host, path, query, ""))


def normalize_title(title: str) -> str:
    t = re.sub(r"^comment on:\s*", "", title.lower())
    t = re.sub(r"\[[^\]]*\]", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def shingles(text: str, n: int = 3) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < n:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def similarity(a: str, b: str) -> float:
    sa, sb = shingles(a), shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def find_duplicate(conn, platform: str, post_id: str, url: str, title: str, body: str,
                   author: str | None) -> str | None:
    """Return the lead_id this post duplicates, or None."""
    row = conn.execute("SELECT lead_id FROM lead_sources WHERE platform=? AND post_id=?",
                       (platform, post_id)).fetchone()
    if row:
        return row["lead_id"]
    row = conn.execute("SELECT lead_id FROM leads WHERE canonical_url=?", (canonical_url(url),)).fetchone()
    if row:
        return row["lead_id"]
    norm = normalize_title(title)
    if len(norm) >= 25:
        row = conn.execute(
            "SELECT lead_id FROM leads WHERE norm_title=? AND published_at >= datetime('now','-30 days')",
            (norm,)).fetchone()
        if row:
            return row["lead_id"]
    text = f"{title} {body}"
    if len(shingles(text)) < 8:
        return None
    candidates = conn.execute(
        "SELECT lead_id, title, body, author FROM leads WHERE published_at >= datetime('now','-14 days') "
        "ORDER BY published_at DESC LIMIT 3000").fetchall()
    for c in candidates:
        sim = similarity(text, f"{c['title']} {c['body']}")
        same_author = author and c["author"] == author
        if sim >= SIMILARITY_THRESHOLD or (same_author and sim >= 0.4):
            return c["lead_id"]
    return None
