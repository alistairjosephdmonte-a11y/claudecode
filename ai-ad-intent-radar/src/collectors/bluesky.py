from __future__ import annotations

import logging
from datetime import datetime

from src.collectors.base import Collector
from src.discovery.queries import fulltext_queries
from src.models import RawPost
from src.timeutil import parse_ts

log = logging.getLogger("radar.bluesky")

API = "https://api.bsky.app/xrpc"


def post_url(uri: str, handle: str) -> str:
    rkey = uri.rsplit("/", 1)[-1]
    return f"https://bsky.app/profile/{handle}/post/{rkey}"


class BlueskyCollector(Collector):
    name = "bluesky"

    def collect(self, since: datetime) -> list[RawPost]:
        posts: dict[str, RawPost] = {}
        limit = min(int(self.cfg.get("max_results_per_query", 50)), 100)
        for query in fulltext_queries():
            data = self.get_json(f"{API}/app.bsky.feed.searchPosts", params={
                "q": query, "sort": "latest", "limit": limit,
                "since": since.strftime("%Y-%m-%dT%H:%M:%SZ")}, pause=1.0)
            self.queries_run += 1
            for p in data.get("posts", []):
                record = p.get("record") or {}
                text = record.get("text") or ""
                handle = (p.get("author") or {}).get("handle", "unknown")
                uri = p.get("uri", "")
                if not uri or uri in posts:
                    continue
                posts[uri] = RawPost(
                    platform="bluesky", source="Bluesky search", post_id=uri,
                    url=post_url(uri, handle), title=text.split("\n")[0][:140], body=text,
                    author=handle, published_at=parse_ts(record.get("createdAt") or p["indexedAt"]),
                    query=query)
        return list(posts.values())

    def check_alive(self, post_id: str) -> str:
        data = self.get_json(f"{API}/app.bsky.feed.getPosts", params={"uris": post_id})
        return "live" if data.get("posts") else "deleted"
