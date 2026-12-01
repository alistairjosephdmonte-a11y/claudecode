from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Iterable

from ..models import RawPost

log = logging.getLogger("radar.collect")

USER_AGENT = os.environ.get(
    "RADAR_USER_AGENT", "ai-ad-intent-radar/0.1 (+lead research; respectful polling)"
)


class SourceUnavailable(Exception):
    """Source cannot be accessed through an authorised method right now (missing credentials, 4xx)."""


class Collector:
    name = "base"

    def __init__(self, cfg: dict, queries: dict, state: dict):
        self.cfg = cfg
        self.queries = queries
        self.state = state
        self.requests_made = 0

    def collect(self, since: datetime) -> Iterable[RawPost]:
        raise NotImplementedError

    # Shared polite HTTP helper: backs off on 429/5xx, never retries on auth/forbidden errors.
    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None,
                 retries: int = 3, timeout: int = 30):
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        hdrs.update(headers or {})
        delay = 2.0
        for attempt in range(retries + 1):
            req = urllib.request.Request(url, headers=hdrs)
            try:
                self.requests_made += 1
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403, 404):
                    raise SourceUnavailable(f"{self.name}: HTTP {exc.code} for {url.split('?')[0]}") from exc
                if exc.code == 429 or exc.code >= 500:
                    retry_after = exc.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
                    if attempt < retries:
                        log.warning("%s: HTTP %s, retrying in %.0fs", self.name, exc.code, wait)
                        time.sleep(min(wait, 60))
                        delay *= 2
                        continue
                raise
            except urllib.error.URLError as exc:
                if attempt < retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise SourceUnavailable(f"{self.name}: network error {exc.reason}") from exc
        raise SourceUnavailable(f"{self.name}: exhausted retries")
