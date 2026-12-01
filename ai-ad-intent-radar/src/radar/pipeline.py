from __future__ import annotations

import hashlib
import json
import logging
import urllib.request
from datetime import datetime, timedelta

from . import config, dedup, outreach, scoring
from .collectors import REGISTRY, SourceUnavailable
from .db import Database
from .llm import LLMQualifier
from .models import Lead, LeadStatus, RawPost, utcnow
from .notify import deliver_pending, format_alert
from .qualify import Qualifier

log = logging.getLogger("radar.pipeline")

STORE_MIN_SCORE = 30   # NURTURE and above are stored; lower scores only go to seen_posts


class Pipeline:
    def __init__(self, db: Database | None = None, now: datetime | None = None):
        self.db = db or Database()
        self.now = now or utcnow()
        self.scoring = config.load("scoring")
        self.sources = config.load("sources")
        self.queries = config.load("search_queries")
        self.schedules = config.load("schedules")
        self.portfolio = config.load("portfolio")
        self.qualifier = Qualifier(self.scoring, self.queries)
        self.llm = LLMQualifier(self.scoring.get("llm", {}))
        self._recent: list[Lead] | None = None
        self._texts: dict[str, str] = {}

    # ------------------------------------------------------------------ running
    def run(self, tier: str = "all", backfill: bool = False) -> dict:
        summary = {"sources": {}, "new_leads": 0, "alerts": 0, "started_at": self.now.isoformat()}
        for name, cfg in self.sources.items():
            if name == "unavailable" or not isinstance(cfg, dict) or not cfg.get("enabled"):
                continue
            if tier != "all" and cfg.get("tier") != tier:
                continue
            summary["sources"][name] = self.run_source(name, cfg, backfill)
            summary["new_leads"] += summary["sources"][name].get("new_leads", 0)
        summary["alerts"] = deliver_pending(self.db)
        return summary

    def run_source(self, name: str, cfg: dict, backfill: bool) -> dict:
        state = self.db.get_state(name)
        last = state.get("_last_run_at")
        max_back = timedelta(days=self.schedules.get("backfill_days", 7))
        if backfill or not last:
            since = self.now - max_back
        else:
            since = max(datetime.fromisoformat(last) - timedelta(hours=2), self.now - max_back)
        run_id = self.db.start_run("backfill" if backfill or not last else "incremental", name)
        collector = REGISTRY[name](cfg, self.queries, state)
        fetched = analysed = new = 0
        try:
            for post in collector.collect(since):
                fetched += 1
                result = self.process(post)
                analysed += result != "seen"
                new += result == "new"
            self.db.set_state(name, collector.state)
            note = f"since {since.isoformat()} | requests={collector.requests_made}"
            self.db.finish_run(run_id, True, fetched, analysed, new, note)
            log.info("%s: fetched=%d analysed=%d new=%d", name, fetched, analysed, new)
            return {"ok": True, "fetched": fetched, "analysed": analysed, "new_leads": new}
        except SourceUnavailable as exc:
            self.db.finish_run(run_id, False, fetched, analysed, new, f"UNAVAILABLE: {exc}")
            log.warning("source %s unavailable: %s", name, exc)
            return {"ok": False, "error": str(exc), "fetched": fetched, "new_leads": new}
        except Exception as exc:  # noqa: BLE001 - one source must never stop the others
            self.db.finish_run(run_id, False, fetched, analysed, new, f"ERROR: {type(exc).__name__}: {exc}")
            log.exception("source %s failed", name)
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "fetched": fetched, "new_leads": new}

    # ------------------------------------------------------------------ one post
    def _recent_leads(self) -> list[Lead]:
        if self._recent is None:
            self._recent = self.db.recent_leads(self.scoring["dedup"]["lookback_days"])
            self._texts = {l.lead_id: f"{l.title} {l.excerpt}" for l in self._recent}
        return self._recent

    def process(self, post: RawPost) -> str:
        key = dedup.post_key(post)
        if self.db.seen(key):
            return "seen"
        canon = dedup.canonical_url(post.url)
        existing = self.db.find_by_url(canon) or self.db.find_by_hash(dedup.content_hash(post))
        if existing:
            self._attach_source(existing, post)
            self.db.mark_seen(key, post.platform, existing.score, existing.lead_id, post.published_at)
            return "duplicate"

        s = self.qualifier.analyse(post)
        total, breakdown = scoring.score(s, post.published_at, self.now, self.scoring)

        llm_checked = False
        if (not s.exclusion and total >= self.scoring.get("llm", {}).get("min_rule_score", 50)
                and self.llm.available):
            verdict = self.llm.check(post.title, post.body, post.platform, post.source)
            if verdict:
                llm_checked = True
                if not verdict["is_buyer"]:
                    s.exclusion = f"LLM: {verdict.get('exclusion_reason') or 'not a buyer'}"
                if verdict.get("still_open") is False:
                    s.exclusion = "LLM: requirement appears closed"
                s.requirement = verdict.get("requirement_summary") or s.requirement

        keep = total >= STORE_MIN_SCORE or (s.exclusion and s.intent_points > 0 and s.relevance_points >= 15)
        if not keep:
            self.db.mark_seen(key, post.platform, total, None, post.published_at)
            return "rejected"

        dup = dedup.find_duplicate(post, self._recent_leads(), self.scoring["dedup"]["similarity_threshold"], self._texts)
        if dup:
            self._attach_source(dup, post)
            self.db.mark_seen(key, post.platform, total, dup.lead_id, post.published_at)
            return "duplicate"

        lead = self._build_lead(post, s, total, breakdown, llm_checked)
        self.db.upsert_lead(lead, key, canon, dedup.normalise_title(post.title))
        self.db.mark_seen(key, post.platform, total, lead.lead_id, post.published_at)
        self._recent_leads().append(lead)
        self._texts[lead.lead_id] = f"{lead.title} {lead.excerpt}"

        alert_cfg = self.scoring["alerts"]
        if (lead.status != LeadStatus.EXCLUDED and lead.score >= alert_cfg["min_score"]
                and lead.post_age_hours <= alert_cfg["max_age_hours"] and not self.db.alert_exists(lead.lead_id)):
            self.db.create_alert(lead.lead_id, format_alert(lead))
        return "new"

    def _build_lead(self, post: RawPost, s, total: int, breakdown: dict, llm_checked: bool) -> Lead:
        hours = scoring.age_hours(post.published_at, self.now)
        lead = Lead(
            lead_id="L" + hashlib.sha1(dedup.post_key(post).encode()).hexdigest()[:10],
            platform=post.platform,
            source=post.source,
            title=post.title[:300],
            url=post.url,
            published_at=post.published_at,
            discovered_at=self.now,
            post_age_hours=round(hours, 2),
            recency_class=scoring.recency_class(hours, self.scoring),
            business_name=post.company,
            business_website=post.company_url or s.website,
            author_handle=post.author,
            professional_role=s.role,
            country=s.country,
            industry=s.industry,
            service_requirement=s.requirement,
            excerpt=s.excerpt,
            summary=s.requirement,
            budget_text=s.budget_text,
            budget_amount=s.budget_amount,
            currency=s.currency,
            budget_usd=round(s.budget_usd, 2) if s.budget_usd else None,
            deadline=s.deadline,
            engagement=s.engagement,
            intent_category=s.intent_category,
            score=total,
            score_breakdown={**breakdown, "notes": s.notes} if s.notes else breakdown,
            priority=scoring.priority(total, self.scoring),
            confidence=s.confidence,
            exclusion_reason=s.exclusion,
            query=post.query,
            kind=post.kind,
            sources=[{"platform": post.platform, "source": post.source, "url": post.url,
                      "published_at": post.published_at.isoformat()}],
            content_hash=dedup.content_hash(post),
            llm_checked=llm_checked,
            last_verified_at=self.now,
        )
        channel, contact = outreach.recommended_channel(lead)
        if s.contact_email:
            channel, contact = f"Email provided in the post: {s.contact_email}", "available"
        lead.outreach_channel, lead.contact_status = channel, contact
        item, note = outreach.match_portfolio(lead, self.portfolio)
        lead.portfolio_match = note

        if s.exclusion:
            lead.status = LeadStatus.EXCLUDED
        elif hours > 24 * 7:
            lead.status = LeadStatus.ARCHIVED
        elif lead.priority in ("HOT", "HIGH PRIORITY"):
            lead.outreach_draft = outreach.draft(lead, item)
            lead.status = LeadStatus.AWAITING_APPROVAL
            lead.next_follow_up = (self.now + timedelta(days=1)).date().isoformat()
        else:
            lead.status = LeadStatus.QUALIFIED if total >= 50 else LeadStatus.DISCOVERED
        return lead

    def _attach_source(self, lead: Lead, post: RawPost) -> None:
        if any(src["url"] == post.url for src in lead.sources):
            return
        lead.sources.append({"platform": post.platform, "source": post.source, "url": post.url,
                             "published_at": post.published_at.isoformat()})
        self.db.save_lead(lead)

    # ------------------------------------------------------------------ re-verification
    def verify_open_leads(self) -> dict:
        """Re-check that HOT/HIGH/Qualified leads still exist (HN items and Reddit posts)."""
        checked = flagged = 0
        for lead in self.db.all_leads():
            if lead.status not in (LeadStatus.AWAITING_APPROVAL, LeadStatus.QUALIFIED, LeadStatus.APPROVED):
                continue
            if lead.platform != "hackernews":
                continue   # Reddit re-checks run inside the authorised Reddit client; job boards via feed presence
            item_id = lead.url.split("id=")[-1]
            try:
                with urllib.request.urlopen(
                        f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=20) as resp:
                    item = json.loads(resp.read() or b"null")
            except Exception:  # noqa: BLE001
                continue
            checked += 1
            if not item or item.get("deleted") or item.get("dead"):
                lead.status = LeadStatus.ARCHIVED
                lead.outcome = "source deleted or dead"
                flagged += 1
            lead.last_verified_at = self.now
            self.db.save_lead(lead)
        return {"checked": checked, "flagged": flagged}
