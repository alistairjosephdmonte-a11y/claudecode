"""Reddit via the official OAuth API (application-only). No scraping, no logged-out endpoints."""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime

from src.collectors.base import Collector, SourceUnavailable
from src.config import DATA_DIR, load
from src.discovery.queries import reddit_queries
from src.models import RawPost
from src.timeutil import parse_ts

log = logging.getLogger("radar.reddit")

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
API = "https://oauth.reddit.com"
VALIDATION_FILE = "subreddit_validation.json"


class RedditCollector(Collector):
    name = "reddit"

    def __init__(self, cfg, client=None):
        super().__init__(cfg, client)
        self._token = None

    def _auth_headers(self) -> dict:
        if self._token is None:
            cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
            if not cid or not secret:
                raise SourceUnavailable("REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET not set")
            resp = self.client.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                                    auth=(cid, secret), headers={"User-Agent": self.cfg["user_agent"]})
            if resp.status_code != 200:
                raise SourceUnavailable(f"Reddit token request failed: HTTP {resp.status_code}")
            self._token = resp.json()["access_token"]
        return {"Authorization": f"bearer {self._token}", "User-Agent": self.cfg["user_agent"]}

    def active_subreddits(self) -> list[str]:
        subs = list(self.cfg.get("subreddits", []))
        path = DATA_DIR / VALIDATION_FILE
        if path.exists():
            results = json.loads(path.read_text())
            subs = [s for s in subs if results.get(s, {}).get("usable", True)]
        return subs

    def collect(self, since: datetime) -> list[RawPost]:
        headers = self._auth_headers()
        subs = self.active_subreddits()
        hours = (datetime.now(since.tzinfo) - since).total_seconds() / 3600
        window = "day" if hours <= 24 else "week" if hours <= 168 else "month"
        posts: dict[str, RawPost] = {}
        limit = min(int(self.cfg.get("max_results_per_query", 50)), 100)
        for i in range(0, len(subs), 10):  # multireddit groups keep URLs short
            group = "+".join(subs[i:i + 10])
            for query in reddit_queries():
                data = self.get_json(f"{API}/r/{group}/search", headers=headers, params={
                    "q": query, "restrict_sr": "on", "sort": "new", "t": window,
                    "limit": limit, "raw_json": 1}, pause=1.1)
                self.queries_run += 1
                for child in data.get("data", {}).get("children", []):
                    post = self._from_submission(child.get("data", {}), query)
                    if post and post.published_at >= since and post.post_id not in posts:
                        posts[post.post_id] = post
        if self.cfg.get("include_comments", True):
            for post in self._recent_comments(subs, headers, since):
                posts.setdefault(post.post_id, post)
        return list(posts.values())

    def _from_submission(self, d: dict, query: str) -> RawPost | None:
        if not d.get("id"):
            return None
        return RawPost(
            platform="reddit", source=f"r/{d.get('subreddit')}", post_id=f"t3_{d['id']}",
            url="https://www.reddit.com" + d.get("permalink", ""), title=d.get("title", ""),
            body=d.get("selftext", ""), author=d.get("author"),
            published_at=parse_ts(d["created_utc"]), query=query,
            extra={"flair": d.get("link_flair_text"), "removed": bool(d.get("removed_by_category"))})

    def _recent_comments(self, subs, headers, since) -> list[RawPost]:
        """Latest public comments per community, filtered locally for intent + service words."""
        intent = re.compile(r"\b(looking for|need|hiring|recommend|seeking|outsource|white[- ]label)\b", re.I)
        service = re.compile(r"\b(ai (video|ads?|commercial|advertis\w*|ugc|filmmak\w*)|video ads?|ugc|commercial)\b", re.I)
        out = []
        for sub in subs:
            data = self.get_json(f"{API}/r/{sub}/comments", headers=headers,
                                 params={"limit": 100, "raw_json": 1}, pause=1.1)
            self.queries_run += 1
            for child in data.get("data", {}).get("children", []):
                d = child.get("data", {})
                body = d.get("body", "")
                created = parse_ts(d.get("created_utc", 0))
                if created < since or not (intent.search(body) and service.search(body)):
                    continue
                out.append(RawPost(
                    platform="reddit", source=f"r/{sub}", post_id=f"t1_{d['id']}",
                    url="https://www.reddit.com" + d.get("permalink", ""),
                    title=f"Comment on: {d.get('link_title', '')}"[:200], body=body,
                    author=d.get("author"), published_at=created,
                    query="recent comments scan (local intent filter)", kind="comment",
                    parent_title=d.get("link_title")))
        return out

    def validate_subreddits(self) -> dict:
        headers = self._auth_headers()
        min_subs = int(self.cfg.get("min_subscribers", 1000))
        results = {}
        for sub in self.cfg.get("subreddits", []):
            try:
                about = self.get_json(f"{API}/r/{sub}/about", headers=headers, pause=1.1).get("data", {})
                newest = self.get_json(f"{API}/r/{sub}/new", headers=headers,
                                       params={"limit": 5}, pause=1.1)
                times = [c["data"]["created_utc"] for c in newest.get("data", {}).get("children", [])]
                days_since_post = ((datetime.now().timestamp() - max(times)) / 86400) if times else None
                usable = (about.get("subreddit_type") == "public" and not about.get("over18")
                          and (about.get("subscribers") or 0) >= min_subs
                          and days_since_post is not None and days_since_post < 7)
                results[sub] = {"exists": True, "type": about.get("subreddit_type"),
                                "subscribers": about.get("subscribers"),
                                "days_since_last_post": days_since_post, "usable": usable}
            except Exception as exc:  # noqa: BLE001 - record and continue
                results[sub] = {"exists": False, "error": str(exc), "usable": False}
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / VALIDATION_FILE).write_text(json.dumps(results, indent=2))
        return results

    def check_alive(self, post_id: str) -> str:
        data = self.get_json(f"{API}/api/info", headers=self._auth_headers(), params={"id": post_id})
        children = data.get("data", {}).get("children", [])
        if not children:
            return "deleted"
        d = children[0]["data"]
        if d.get("removed_by_category") or d.get("author") == "[deleted]" or d.get("body") == "[removed]":
            return "deleted"
        return "edited" if d.get("edited") else "live"


def restricted_communities() -> set[str]:
    return {s.lower() for s in load("sources")["reddit"].get("restrict_outreach", [])}
