from __future__ import annotations

import base64
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Iterable

from ..models import RawPost, utcnow
from .base import USER_AGENT, Collector, SourceUnavailable

log = logging.getLogger("radar.reddit")

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
API = "https://oauth.reddit.com"

# Reddit search supports AND/OR/NOT and quotes. Each compound query = intent x service.
COMPOUND_QUERIES = [
    '(hiring OR "looking for" OR "need someone" OR seeking OR recommend) ("AI video" OR "AI ads" OR "AI commercial" OR "AI production")',
    '("white label" OR outsource OR "production partner") ("AI video" OR "generative AI" OR "AI advertising")',
    '(budget OR paid OR ASAP OR urgent) ("AI filmmaker" OR "AI video creator" OR "AI video editor" OR "AI advertising agency")',
    '(hiring OR "looking for" OR need) ("UGC ads" OR "video ads" OR "product video" OR "ad creatives")',
    '(hiring OR "looking for" OR need) (Runway OR Higgsfield OR Kling OR Veo OR Sora) (ads OR commercial OR brand)',
]


class RedditCollector(Collector):
    """Reddit Data API via OAuth (application-only). Never falls back to anonymous scraping."""

    name = "reddit"

    def __init__(self, cfg: dict, queries: dict, state: dict):
        super().__init__(cfg, queries, state)
        self.client_id = os.environ.get("REDDIT_CLIENT_ID")
        self.client_secret = os.environ.get("REDDIT_CLIENT_SECRET")
        self.user_agent = os.environ.get("REDDIT_USER_AGENT", USER_AGENT)
        self.token: str | None = None
        self.min_interval = 60.0 / max(1, int(cfg.get("max_requests_per_minute", 60)))
        self._last = 0.0
        self.validation: dict = {}

    # -- auth ---------------------------------------------------------------
    def _authenticate(self) -> None:
        if not (self.client_id and self.client_secret):
            raise SourceUnavailable(
                "reddit: REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET not set - register a Reddit API app "
                "(https://www.reddit.com/prefs/apps) and add the secrets"
            )
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        req = urllib.request.Request(
            TOKEN_URL,
            data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode(),
            headers={"Authorization": f"Basic {basic}", "User-Agent": self.user_agent},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                self.token = json.loads(resp.read())["access_token"]
        except urllib.error.HTTPError as exc:
            raise SourceUnavailable(f"reddit: token request failed with HTTP {exc.code}") from exc

    def _get(self, path: str, params: dict) -> dict:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        return self.get_json(f"{API}{path}", {**params, "raw_json": 1},
                             headers={"Authorization": f"Bearer {self.token}", "User-Agent": self.user_agent})

    # -- community validation ---------------------------------------------------
    def _validate(self, name: str) -> tuple[bool, str]:
        rules = self.cfg.get("validation", {})
        try:
            about = self._get(f"/r/{name}/about", {}).get("data", {})
        except SourceUnavailable as exc:
            return False, f"not accessible ({exc})"
        if about.get("subreddit_type") != "public":
            return False, f"type={about.get('subreddit_type')}"
        if about.get("over18"):
            return False, "NSFW"
        subs = about.get("subscribers") or 0
        if subs < rules.get("min_subscribers", 1000):
            return False, f"only {subs} subscribers"
        newest = self._get(f"/r/{name}/new", {"limit": 1}).get("data", {}).get("children", [])
        if newest:
            age_days = (time.time() - newest[0]["data"]["created_utc"]) / 86400
            if age_days > rules.get("max_days_since_last_post", 14):
                return False, f"inactive ({age_days:.0f} days since last post)"
        return True, f"{subs} subscribers"

    def _to_post(self, d: dict, query: str, kind: str) -> RawPost:
        if kind == "comment":
            title = f"Comment on: {d.get('link_title', '')}"
            body = d.get("body", "")
            url = f"https://www.reddit.com{d.get('permalink', '')}"
        else:
            title = d.get("title", "")
            body = d.get("selftext", "")
            url = f"https://www.reddit.com{d.get('permalink', '')}"
        return RawPost(
            platform="reddit",
            source=f"r/{d.get('subreddit', '')}",
            post_id=d.get("name") or d.get("id"),
            url=url,
            title=title,
            body=body or "",
            author=d.get("author"),
            published_at=datetime.fromtimestamp(d["created_utc"], tz=timezone.utc),
            query=query,
            kind=kind,
            extra={"flair": d.get("link_flair_text"), "removed": d.get("removed_by_category"),
                   "locked": d.get("locked"), "num_comments": d.get("num_comments")},
        )

    def collect(self, since: datetime) -> Iterable[RawPost]:
        self._authenticate()
        window = self.cfg.get("search_window", "week")
        communities = [c for c in self.cfg.get("communities", []) if c.get("status") != "removed"]
        statuses = self.state.setdefault("community_status", {})

        for c in communities:
            name = c["name"]
            if name not in statuses:
                ok, why = self._validate(name)
                statuses[name] = {"active": ok, "reason": why, "checked_at": utcnow().isoformat()}
                log.info("r/%s validation: %s (%s)", name, ok, why)
            if not statuses[name]["active"]:
                continue
            # Newest posts are classified locally (catches phrasing the search misses).
            listing = self._get(f"/r/{name}/new", {"limit": 100}).get("data", {}).get("children", [])
            for child in listing:
                post = self._to_post(child["data"], f"r/{name}/new", "post")
                if post.published_at >= since:
                    yield post
            for q in COMPOUND_QUERIES:
                res = self._get(f"/r/{name}/search", {"q": q, "restrict_sr": 1, "sort": "new",
                                                      "t": window, "limit": 100, "type": "link"})
                for child in res.get("data", {}).get("children", []):
                    post = self._to_post(child["data"], q, "post")
                    if post.published_at >= since:
                        yield post
            if self.cfg.get("include_comments", True):
                res = self._get(f"/r/{name}/comments", {"limit": 100})
                for child in res.get("data", {}).get("children", []):
                    post = self._to_post(child["data"], f"r/{name}/comments", "comment")
                    if post.published_at >= since:
                        yield post

        # Site-wide search surfaces opportunities (and new communities) outside the list.
        for q in COMPOUND_QUERIES:
            res = self._get("/search", {"q": q, "sort": "new", "t": window, "limit": 100, "type": "link"})
            for child in res.get("data", {}).get("children", []):
                post = self._to_post(child["data"], f"sitewide: {q}", "post")
                if post.published_at >= since:
                    yield post
