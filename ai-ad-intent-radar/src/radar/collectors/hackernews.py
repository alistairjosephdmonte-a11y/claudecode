from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import Iterable

from ..models import RawPost
from .base import Collector

TAG_RE = re.compile(r"<[^>]+>")


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = text.replace("<p>", "\n").replace("<br>", "\n")
    return html.unescape(TAG_RE.sub("", text)).strip()


class HackerNewsCollector(Collector):
    """Official HN Search API (Algolia). Searches stories and comments by date."""

    name = "hackernews"

    def collect(self, since: datetime) -> Iterable[RawPost]:
        api = self.cfg.get("api", "https://hn.algolia.com/api/v1/search_by_date")
        seen: set[str] = set()
        for query in self.queries.get("keyword_queries", []):
            data = self.get_json(api, {
                "query": query,
                "tags": "(story,comment)",
                "numericFilters": f"created_at_i>{int(since.timestamp())}",
                "hitsPerPage": self.cfg.get("hits_per_query", 50),
            })
            for hit in data.get("hits", []):
                oid = str(hit.get("objectID"))
                if oid in seen:
                    continue
                seen.add(oid)
                is_comment = "comment" in (hit.get("_tags") or [])
                title = hit.get("title") or hit.get("story_title") or ""
                body = clean(hit.get("comment_text") or hit.get("story_text"))
                yield RawPost(
                    platform="hackernews",
                    source=f"HN: {hit.get('story_title') or 'story'}" if is_comment else "HN stories",
                    post_id=oid,
                    url=f"https://news.ycombinator.com/item?id={oid}",
                    title=title if not is_comment else f"Comment on: {title}",
                    body=body,
                    author=hit.get("author"),
                    published_at=datetime.fromtimestamp(hit["created_at_i"], tz=timezone.utc),
                    query=query,
                    kind="comment" if is_comment else "post",
                    extra={"story_url": hit.get("story_url") or hit.get("url")},
                )
