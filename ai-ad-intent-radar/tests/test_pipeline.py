import re

import pytest

from conftest import NOW
from radar import dedup, outreach
from radar.collectors import SourceUnavailable
from radar.collectors.reddit import RedditCollector
from radar.models import LeadStatus
from radar.pipeline import Pipeline

HOT_TITLE = "[Hiring] AI video creator for product commercials - $5,000 budget"
HOT_BODY = ("We're a DTC skincare brand looking for an experienced AI video creator to make 6 AI product ads "
            "for Meta and TikTok this month. Budget is $5,000. Need them by next week.")


def test_hot_lead_is_stored_drafted_and_alerted(db, make_post):
    pipe = Pipeline(db, now=NOW)
    assert pipe.process(make_post(HOT_TITLE, HOT_BODY, hours_old=1)) == "new"
    [lead] = db.all_leads()
    assert lead.priority == "HOT" and lead.status == LeadStatus.AWAITING_APPROVAL
    assert lead.outreach_draft and outreach.PLACEHOLDER in lead.outreach_draft
    words = len(re.findall(r"\b[\w'-]+\b", lead.outreach_draft.replace(outreach.PLACEHOLDER, "")))
    assert 40 <= words <= 90
    assert db.alert_exists(lead.lead_id)
    assert lead.contact_status == "platform-native"


def test_same_post_is_not_processed_twice(db, make_post):
    pipe = Pipeline(db, now=NOW)
    post = make_post(HOT_TITLE, HOT_BODY, post_id="t3_same")
    assert pipe.process(post) == "new"
    assert pipe.process(post) == "seen"
    assert len(db.all_leads()) == 1


def test_crosspost_is_consolidated(db, make_post):
    pipe = Pipeline(db, now=NOW)
    a = make_post(HOT_TITLE, HOT_BODY, post_id="t3_a", source="r/forhire")
    b = make_post(HOT_TITLE, HOT_BODY + " Thanks!", post_id="t3_b", source="r/ecommerce",
                  url="https://www.reddit.com/r/ecommerce/comments/t3_b/")
    assert pipe.process(a) == "new"
    assert pipe.process(b) == "duplicate"
    [lead] = db.all_leads()
    assert len(lead.sources) == 2


def test_old_hot_post_not_alerted(db, make_post):
    pipe = Pipeline(db, now=NOW)
    pipe.process(make_post(HOT_TITLE, HOT_BODY, hours_old=30))
    [lead] = db.all_leads()
    assert lead.priority != "HOT" and not db.alert_exists(lead.lead_id)


def test_excluded_post_is_flagged_not_drafted(db, make_post):
    pipe = Pipeline(db, now=NOW)
    pipe.process(make_post("Need AI video ads", "Looking for an AI video creator to make ads, unpaid for exposure"))
    [lead] = db.all_leads()
    assert lead.status == LeadStatus.EXCLUDED and lead.outreach_draft is None


def test_low_score_only_marked_seen(db, make_post):
    pipe = Pipeline(db, now=NOW)
    assert pipe.process(make_post("Cool AI art", "Look at this picture I made")) == "rejected"
    assert db.all_leads() == []


def test_canonical_url():
    assert dedup.canonical_url("https://old.reddit.com/r/x/comments/abc/t/?utm=1") == "https://reddit.com/r/x/comments/abc/t"
    assert dedup.canonical_url("https://news.ycombinator.com/item?id=123") == "https://news.ycombinator.com/item?id=123"


def test_reddit_without_credentials_is_unavailable(monkeypatch):
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    with pytest.raises(SourceUnavailable):
        list(RedditCollector({"communities": []}, {}, {}).collect(NOW))


def test_failed_source_does_not_stop_others(db, monkeypatch):
    pipe = Pipeline(db, now=NOW)
    pipe.sources = {"reddit": {"enabled": True, "tier": "high", "communities": []},
                    "hackernews": {"enabled": True, "tier": "high"}}
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    from radar.collectors import hackernews
    monkeypatch.setattr(hackernews.HackerNewsCollector, "collect", lambda self, since: iter(()))
    out = pipe.run(tier="high")
    assert out["sources"]["reddit"]["ok"] is False
    assert out["sources"]["hackernews"]["ok"] is True


def test_status_history(db, make_post):
    pipe = Pipeline(db, now=NOW)
    pipe.process(make_post(HOT_TITLE, HOT_BODY))
    [lead] = db.all_leads()
    db.set_status(lead.lead_id, LeadStatus.APPROVED)
    rows = db.conn.execute("SELECT * FROM status_history").fetchall()
    assert rows[0]["to_status"] == "Approved"


def test_portfolio_never_uses_unapproved_link(make_post):
    from radar import config
    portfolio = config.load("portfolio")
    item = portfolio["items"][0]
    assert outreach.portfolio_link(item) == outreach.PLACEHOLDER
    assert outreach.portfolio_link({**item, "permission_to_use": True, "public_url": "https://vimeo.com/1"}) == "https://vimeo.com/1"


def test_portfolio_match_uses_buyer_text(make_post):
    from radar.models import Lead
    base = dict(platform="freelancer", source="x", url="u", published_at=NOW, discovered_at=NOW,
                post_age_hours=1, recency_class="Immediate", lead_id="L1")
    scifi = Lead(title="AI Futuristic Sci-Fi Short Film", excerpt="cyberpunk city, neon, chase scene",
                 industry="home & lifestyle", **base)
    item, note = outreach.match_portfolio(scifi)
    assert item is None and "suggest" in note
    shampoo = Lead(title="AI ad for our shampoo brand", excerpt="haircare product reel", **base)
    item, _ = outreach.match_portfolio(shampoo)
    assert item["id"] == "haircare-product-vertical"
