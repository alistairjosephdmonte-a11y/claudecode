from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Iterable

from ..models import RawPost, utcnow
from .base import Collector
from .hackernews import clean

# Matched against the job TITLE only: company boilerplate in descriptions causes false hits.
ROLE_HINT = re.compile(
    r"\b(video\w*|ugc|motion (design|graphics)\w*|animat\w*|film\w*|videograph\w*|content creator|"
    r"creative (producer|director|strategist|lead)|ad creatives?|ai (artist|creator|creative)|generative|cgi|3d artist|"
    r"editor)\b",
    re.I,
)


class RemoteOKCollector(Collector):
    """Remote OK public API. Terms require linking back and crediting Remote OK."""

    name = "remoteok"

    def collect(self, since: datetime) -> Iterable[RawPost]:
        data = self.get_json(self.cfg.get("api", "https://remoteok.com/api"))
        for job in data:
            if not isinstance(job, dict) or "id" not in job:
                continue  # first element is the legal notice
            published = datetime.fromisoformat(job["date"].replace("Z", "+00:00"))
            if published < since:
                continue
            if not ROLE_HINT.search(job.get("position", "")):
                continue
            yield RawPost(
                platform="remoteok",
                source="Remote OK",
                post_id=str(job["id"]),
                url=job.get("url") or f"https://remoteok.com/remote-jobs/{job['id']}",
                title=f"[Hiring] {job.get('position','')} at {job.get('company','')}",
                body=clean(job.get("description"))[:4000],
                author=None,
                published_at=published,
                query="remoteok:all",
                kind="job",
                company=job.get("company"),
                location=job.get("location") or None,
                apply_url=job.get("apply_url") or job.get("url"),
                extra={"salary_min": job.get("salary_min"), "salary_max": job.get("salary_max"),
                       "tags": job.get("tags"), "job_type": " ".join(job.get("tags") or [])},
            )


class RemotiveCollector(Collector):
    """Remotive public API. Credit Remotive and link to listings; poll sparingly."""

    name = "remotive"
    SEARCHES = ("video", "ugc", "motion", "creative", "content creator", "generative", "animator")

    def collect(self, since: datetime) -> Iterable[RawPost]:
        last = self.state.get("_last_run_at")
        min_gap = timedelta(hours=self.cfg.get("min_hours_between_runs", 6))
        if last and utcnow() - datetime.fromisoformat(last) < min_gap:
            return
        seen: set[str] = set()
        for term in self.SEARCHES:
            data = self.get_json(self.cfg.get("api", "https://remotive.com/api/remote-jobs"),
                                 {"search": term, "limit": 100})
            for job in data.get("jobs", []):
                jid = str(job["id"])
                if jid in seen:
                    continue
                seen.add(jid)
                published = datetime.fromisoformat(job["publication_date"]).replace(tzinfo=timezone.utc)
                if published < since:
                    continue
                if not ROLE_HINT.search(job.get("title", "")):
                    continue
                yield RawPost(
                    platform="remotive",
                    source=f"Remotive / {job.get('category','')}",
                    post_id=jid,
                    url=job["url"],
                    title=f"[Hiring] {job.get('title','')} at {job.get('company_name','')}",
                    body=clean(job.get("description"))[:4000],
                    published_at=published,
                    query=f"remotive:{term}",
                    kind="job",
                    company=job.get("company_name"),
                    location=job.get("candidate_required_location"),
                    apply_url=job["url"],
                    extra={"salary": job.get("salary"), "job_type": job.get("job_type")},
                )
