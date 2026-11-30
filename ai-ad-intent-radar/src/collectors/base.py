from __future__ import annotations

import html
import logging
import re
import time
from datetime import datetime

import httpx

from src.models import RawPost

log = logging.getLogger("radar.collect")

USER_AGENT = "ai-ad-intent-radar/0.1 (public lead research)"


class SourceUnavailable(Exception):
    """Source can't be used right now (missing credentials, blocked, disabled)."""


class Collector:
    name = "base"

    def __init__(self, cfg: dict, client: httpx.Client | None = None):
        self.cfg = cfg
        self.client = client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT},
                                             follow_redirects=True)
        self.queries_run = 0

    def collect(self, since: datetime) -> list[RawPost]:
        raise NotImplementedError

    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None,
                 retries: int = 3, pause: float = 0.6) -> dict:
        last = None
        for attempt in range(retries):
            try:
                resp = self.client.get(url, params=params, headers=headers)
                if resp.status_code == 429 or resp.status_code >= 500:
                    last = f"HTTP {resp.status_code}"
                    time.sleep(2 ** attempt * 2)
                    continue
                if resp.status_code in (401, 403):
                    raise SourceUnavailable(f"HTTP {resp.status_code} from {url.split('?')[0]}")
                resp.raise_for_status()
                time.sleep(pause)
                return resp.json()
            except httpx.TransportError as exc:
                last = repr(exc)
                time.sleep(2 ** attempt)
        raise RuntimeError(f"{url.split('?')[0]} failed after {retries} tries: {last}")


_TAG = re.compile(r"<[^>]+>")


def strip_html(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"<p>|<br\s*/?>", "\n", text, flags=re.I)
    return html.unescape(_TAG.sub("", text)).strip()
