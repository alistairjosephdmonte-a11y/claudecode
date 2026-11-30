from __future__ import annotations

import logging
import re
from datetime import datetime

from src.collectors.base import Collector, strip_html
from src.discovery.queries import fulltext_queries
from src.models import RawPost
from src.timeutil import parse_ts

log = logging.getLogger("radar.hn")

API = "https://hn.algolia.com/api/v1"
ITEM_URL = "https://news.ycombinator.com/item?id={}"
SEEKING = re.compile(r"^\s*seeking\s+freelancer", re.I)


class HackerNewsCollector(Collector):
    name = "hackernews"

    def collect(self, since: datetime) -> list[RawPost]:
        posts: dict[str, RawPost] = {}
        ts = int(since.timestamp())
        if self.cfg.get("seeking_freelancer_threads", True):
            for p in self._seeking_freelancer(ts):
                posts[p.post_id] = p
        if self.cfg.get("search_stories_and_comments", True):
            for query in fulltext_queries():
                data = self.get_json(f"{API}/search_by_date", params={
                    "query": query, "tags": "(story,comment)",
                    "numericFilters": f"created_at_i>{ts}", "hitsPerPage": 50})
                self.queries_run += 1
                for hit in data.get("hits", []):
                    post = self._from_hit(hit, query)
                    if post and post.post_id not in posts:
                        posts[post.post_id] = post
        return list(posts.values())

    def _from_hit(self, hit: dict, query: str) -> RawPost | None:
        oid = hit.get("objectID")
        if not oid:
            return None
        is_comment = "comment" in (hit.get("_tags") or [])
        body = strip_html(hit.get("comment_text") or hit.get("story_text"))
        title = hit.get("title") or ""
        if is_comment:
            title = f"Comment on: {hit.get('story_title') or 'HN thread'}"
        return RawPost(
            platform="hackernews", source="Hacker News" + (" comments" if is_comment else ""),
            post_id=oid, url=ITEM_URL.format(oid), title=title, body=body,
            author=hit.get("author"), published_at=parse_ts(hit["created_at_i"]),
            query=query, kind="comment" if is_comment else "post",
            parent_title=hit.get("story_title"))

    def _seeking_freelancer(self, since_ts: int) -> list[RawPost]:
        data = self.get_json(f"{API}/search_by_date", params={
            "query": "Freelancer? Seeking freelancer?", "tags": "story,author_whoishiring",
            "hitsPerPage": 2})
        self.queries_run += 1
        out = []
        for story in data.get("hits", []):
            thread = self.get_json(f"{API}/items/{story['objectID']}")
            for child in thread.get("children") or []:
                text = strip_html(child.get("text"))
                if not text or not SEEKING.match(text):
                    continue
                created = parse_ts(child["created_at_i"])
                if created.timestamp() < since_ts:
                    continue
                first_line = text.splitlines()[0][:140]
                out.append(RawPost(
                    platform="hackernews", source=story.get("title", "Seeking freelancer"),
                    post_id=str(child["id"]), url=ITEM_URL.format(child["id"]),
                    title=first_line, body=text, author=child.get("author"),
                    published_at=created, query="HN monthly 'Seeking freelancer' thread",
                    kind="comment", parent_title=story.get("title")))
        return out

    def check_alive(self, post_id: str) -> str:
        data = self.get_json(f"{API}/items/{post_id}")
        if not data or data.get("text") is None and data.get("title") is None:
            return "deleted"
        return "live"
