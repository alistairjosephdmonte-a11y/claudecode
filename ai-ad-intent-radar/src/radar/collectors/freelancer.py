from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from ..models import RawPost
from .base import Collector
from .hackernews import clean

API = "https://www.freelancer.com/api/projects/0.1/projects/active/"


class FreelancerCollector(Collector):
    """Freelancer.com public project search (official API, read-only public endpoint).

    Every project is a buyer's request; the contact route is a bid through Freelancer itself.
    Pulls the video/animation/ads categories newest-first, plus single-word tool searches
    (multi-word queries are OR-matched by the API and too noisy).
    """

    name = "freelancer"

    def _page(self, params: dict) -> tuple[list[dict], int]:
        data = self.get_json(API, {**params, "limit": 100, "full_description": "true",
                                   "job_details": "true", "location_details": "true", "sort_field": "time_updated"})
        result = data.get("result", {})
        return result.get("projects", []), int(result.get("total_count") or 0)

    def collect(self, since: datetime) -> Iterable[RawPost]:
        seen: set[int] = set()
        job_ids = self.cfg.get("job_ids", [])
        max_pages = int(self.cfg.get("max_pages", 10))
        cutoff = int(since.timestamp())

        streams = [("category", {"jobs[]": job_ids})] if job_ids else []
        streams += [(f"keyword:{kw}", {"query": kw}) for kw in self.cfg.get("keywords", [])]
        for label, params in streams:
            for page in range(max_pages):
                projects, total = self._page({**params, "offset": page * 100})
                if not projects:
                    break
                for p in projects:
                    if p["id"] in seen or p.get("nonpublic") or p.get("hireme") or p.get("deleted"):
                        continue
                    seen.add(p["id"])
                    if p["time_submitted"] < cutoff:
                        continue
                    yield self._to_post(p, label)
                if projects[-1]["time_submitted"] < cutoff or (page + 1) * 100 >= total:
                    break

    @staticmethod
    def _to_post(p: dict, query: str) -> RawPost:
        budget = p.get("budget") or {}
        currency = (p.get("currency") or {}).get("code")
        country = ((p.get("location") or {}).get("country") or {}).get("name")
        return RawPost(
            platform="freelancer",
            source="Freelancer.com / " + ", ".join(j["name"] for j in (p.get("jobs") or [])[:2]),
            post_id=str(p["id"]),
            url=f"https://www.freelancer.com/projects/{p.get('seo_url', p['id'])}",
            title=p.get("title", ""),
            body=clean(p.get("description") or p.get("preview_description"))[:5000],
            author=None,
            published_at=datetime.fromtimestamp(p["time_submitted"], tz=timezone.utc),
            query=f"freelancer {query}",
            kind="project",
            location=country,
            apply_url=f"https://www.freelancer.com/projects/{p.get('seo_url', p['id'])}",
            extra={"budget_min": budget.get("minimum"), "budget_max": budget.get("maximum"),
                   "currency": currency, "project_type": p.get("type"), "urgent": p.get("urgent"),
                   "bid_count": (p.get("bid_stats") or {}).get("bid_count"),
                   "skills": [j["name"] for j in (p.get("jobs") or [])]},
        )
