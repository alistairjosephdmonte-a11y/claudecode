from datetime import datetime, timedelta, timezone

import pytest

from src.database import db
from src.deduplication.dedupe import canonical_url, normalize_title, similarity
from src.models import Qualification, RawPost
from src.outreach import drafts, portfolio
from src.pipeline import process_post
from src.qualification.rules import classify, extract_budget
from src.scoring.scorer import final_priority, score
from src.timeutil import recency_label

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def post(text, title="", hours_old=1.0, platform="reddit", pid="t3_x1", source="r/marketing", author="founder1"):
    return RawPost(platform=platform, source=source, post_id=pid, url=f"https://www.reddit.com/r/x/comments/{pid}/",
                   title=title, body=text, author=author, published_at=NOW - timedelta(hours=hours_old),
                   query="test query")


def evaluate(p):
    q = classify(p)
    b = score(q, p.published_at, NOW)
    return q, b, final_priority(q, b)


# ---------- qualification ----------

def test_explicit_hiring_ai_ads_with_budget_is_hot():
    p = post("We're a DTC skincare brand. We're looking for an AI video agency to produce 10 AI ads per month "
             "for Meta. Budget is $12k for the first month. Need them by end of the month.",
             title="[Hiring] AI ads production partner")
    q, b, pr = evaluate(p)
    assert q.intent_category == "hiring"
    assert q.service_category == "ai_advertising"
    assert q.budget_amount == 12000 and q.budget_currency == "USD"
    assert q.deadline
    assert b.total >= 85 and pr == "HOT"


def test_recommendation_request():
    p = post("Can anyone recommend a good AI video agency for a product launch commercial? Shopify store, "
             "we sell coffee gear.")
    q, _, pr = evaluate(p)
    assert q.intent_category == "recommendation"
    assert q.service_category in ("ai_video", "ai_advertising")
    assert pr in ("HIGH PRIORITY", "HOT")


def test_agency_white_label_is_recurring_fit():
    p = post("Agency owner here. We need a white-label AI video production partner for ongoing client work, "
             "roughly 20 videos a month.")
    q, b, _ = evaluate(p)
    assert q.buyer_type == "agency"
    assert q.strategic_fit == "agency_recurring"
    assert b.strategic_fit == 10


def test_indirect_problem_never_hot():
    p = post("Video production is too expensive for us. How can we reduce commercial production costs with AI video?")
    q, b, pr = evaluate(p)
    assert q.intent_category == "problem"
    assert pr not in ("HOT", "HIGH PRIORITY")


@pytest.mark.parametrize("text,reason_part", [
    ("[For Hire] I'm a freelance AI video editor, check out my portfolio, DM me for rates.", "self-promotion"),
    ("Looking for an AI video creator for a rev share project, no budget right now.", "unpaid"),
    ("EDIT: hired! Was looking for an AI video editor for our ads.", "filled"),
    ("Need someone to make a deepfake of a celebrity for an AI ad.", "deceptive"),
    ("One product photo, 10 AI video ads. Create UGC ads without hiring creators. Free trial today!", "promotion"),
])
def test_exclusions(text, reason_part):
    q, _, pr = evaluate(post(text))
    assert q.excluded and reason_part in q.exclusion_reason
    assert pr == "REJECT"


def test_tool_question_is_not_a_buyer():
    q, _, pr = evaluate(post("How do I get Kling to keep the same face across clips? Prompts that work for you?"))
    assert pr == "REJECT"


def test_intent_and_service_must_share_a_sentence():
    p = post("We're hiring backend engineers in Berlin.\nUnrelated: AI video tools are everywhere lately.")
    _, _, pr = evaluate(p)
    assert pr == "REJECT"


def test_past_tense_story_is_not_hiring():
    q, _, pr = evaluate(post("I was looking for a new creative outlet and video production made me happy."))
    assert pr == "REJECT"


def test_no_contact_flag():
    q, _, _ = evaluate(post("Looking for an AI video agency for our launch ads. No DMs please, comment below."))
    assert q.do_not_contact


def test_hn_seeking_freelancer_counts_as_hiring():
    p = post("SEEKING FREELANCER | Acme Foods | Remote\nWe need AI generated product videos for our snack launch.",
             title="SEEKING FREELANCER | Acme Foods | Remote", platform="hackernews", pid="999", source="Ask HN")
    q, _, pr = evaluate(p)
    assert q.intent_category == "hiring" and q.business_name == "Acme Foods"
    assert pr != "REJECT"


@pytest.mark.parametrize("text,expected", [
    ("budget is $5k", (5000.0, "USD")),
    ("£2,500 for three ads", (2500.0, "GBP")),
    ("1,000€ base pay", (1000.0, "EUR")),
    ("Budget: AED 15,000", (15000.0, "AED")),
    ("$125 USD/hr", (None, "USD")),
])
def test_budget_extraction(text, expected):
    amount, cur, _ = extract_budget(text)
    assert (amount, cur) == expected


def test_country_only_when_explicit():
    q, _, _ = evaluate(post("We're looking for an AI commercial director. We are based in London."))
    assert q.country == "United Kingdom"
    q2, _, _ = evaluate(post("Looking for an AI video agency. We sold a lot in London last year."))
    assert q2.country is None


# ---------- scoring ----------

@pytest.mark.parametrize("hours,points,label", [
    (1, 20, "Immediate"), (3, 17, "Fresh"), (8, 12, "Active"), (20, 8, "Recent"),
    (48, 4, "Follow-up opportunity"), (100, 0, "Secondary opportunity"), (200, 0, "Archive"),
])
def test_recency_points_and_labels(hours, points, label):
    q = Qualification(intent_category="hiring", service_category="ai_video", strategic_fit="one_time")
    assert score(q, NOW - timedelta(hours=hours), NOW).recency == points
    assert recency_label(hours) == label


@pytest.mark.parametrize("amount,cur,points", [(None, None, 5), (500, "USD", 3), (1500, "USD", 8),
                                               (4000, "GBP", 12), (20000, "USD", 15)])
def test_commercial_potential(amount, cur, points):
    q = Qualification(intent_category="hiring", service_category="ai_video", strategic_fit="one_time",
                      budget_amount=amount, budget_currency=cur)
    assert score(q, NOW, NOW).commercial_potential == points


def test_score_bands():
    q = Qualification(intent_category="hiring", service_category="ai_advertising", strategic_fit="agency_recurring",
                      budget_amount=15000, budget_currency="USD", d2c=True)
    b = score(q, NOW - timedelta(hours=1), NOW)
    assert b.total == 100 and final_priority(q, b) == "HOT"
    old = score(q, NOW - timedelta(days=10), NOW)
    assert old.total == 80 and final_priority(q, old) == "HIGH PRIORITY"


# ---------- dedupe ----------

def test_canonical_url_and_titles():
    assert canonical_url("https://old.reddit.com/r/a/comments/x/?utm=1#c") == "https://reddit.com/r/a/comments/x"
    assert canonical_url("https://news.ycombinator.com/item?id=5") == "https://news.ycombinator.com/item?id=5"
    assert normalize_title("[Hiring] Need AI Ads!!") == "need ai ads"
    assert similarity("need ai video ads for my shopify store asap", "need ai video ads for my shopify store asap") == 1


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.db")
    yield c
    c.close()


HOT_TEXT = ("We're looking for an AI video agency to produce 10 AI ads per month for our Shopify skincare brand. "
            "Budget is $12k. Need them ASAP.")


def test_pipeline_stores_drafts_and_dedupes(conn):
    assert process_post(conn, post(HOT_TEXT, title="[Hiring] AI ads", pid="t3_a"), "incremental", NOW) == "stored"
    # same post again -> seen; crosspost elsewhere -> merged as an extra source, not a new lead
    assert process_post(conn, post(HOT_TEXT, title="[Hiring] AI ads", pid="t3_a"), "incremental", NOW) == "seen"
    assert process_post(conn, post(HOT_TEXT, title="[Hiring] AI ads", pid="t3_b", source="r/ecommerce"),
                        "incremental", NOW) == "duplicate"
    assert conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM lead_sources").fetchone()[0] == 2
    lead = conn.execute("SELECT * FROM leads").fetchone()
    assert lead["outreach_status"] == "awaiting_approval"
    assert lead["outreach_draft"] and lead["status"] == "Qualified"


def test_cross_platform_similar_text_is_merged(conn):
    process_post(conn, post(HOT_TEXT, pid="t3_c"), "incremental", NOW)
    bsky = post(HOT_TEXT + " DM me.", platform="bluesky", pid="at://did:x/app.bsky.feed.post/abc",
                source="Bluesky search", author="founder1.bsky.social")
    assert process_post(conn, bsky, "incremental", NOW) == "duplicate"


def test_status_changes_are_validated_and_logged(conn):
    process_post(conn, post(HOT_TEXT, pid="t3_d"), "incremental", NOW)
    lead_id = conn.execute("SELECT lead_id FROM leads").fetchone()[0]
    db.set_status(conn, lead_id, "Approved")
    assert conn.execute("SELECT outreach_status FROM leads").fetchone()[0] == "approved"
    with pytest.raises(ValueError):
        db.set_status(conn, lead_id, "Sent automatically")
    assert conn.execute("SELECT COUNT(*) FROM status_history").fetchone()[0] == 1


# ---------- outreach ----------

def test_drafts_are_short_and_never_invent_portfolio_links():
    lead = {"platform": "reddit", "author": "brandowner", "requirement": "Looking for an AI video agency for "
            "product launch ads", "title": "", "buyer_type": "brand", "deadline": None, "source": "r/ecommerce"}
    match = portfolio.match("ecommerce", "brand", "shopify product ads")
    assert match["url"] is None and not match["is_portfolio"]  # portfolio.yaml ships empty
    text = drafts.draft(lead, match)
    assert 40 <= len(text.split()) <= 90
    assert "http" not in text


def test_contact_plan_respects_do_not_contact():
    method, status, channel = drafts.contact_plan({"platform": "reddit", "source": "r/x"}, None, True)
    assert status.startswith("do not contact")


def test_no_automatic_sending_anywhere():
    import pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "src"
    code = "\n".join(p.read_text() for p in src.rglob("*.py"))
    assert "/api/submit" not in code and "/api/comment" not in code and "/api/compose" not in code  # no Reddit posting/DM endpoints


# ---------- D2C focus ----------

def test_d2c_need_without_the_word_ai_qualifies():
    p = post("We're looking for someone to make UGC-style video ads for our Shopify skincare brand. "
             "Need 8 variations for Meta each month, budget $2,500/month.")
    q, b, pr = evaluate(p)
    assert q.d2c and q.intent_category == "hiring"
    assert q.service_category == "video_ai_suitable"
    assert pr in ("QUALIFIED", "HIGH PRIORITY", "HOT")


def test_ai_product_video_for_d2c_brand_is_hot():
    p = post("Hiring: we need AI product videos for our DTC coffee brand launch, 12 ads for TikTok and Meta. "
             "Budget is $10k. Need them by end of the month.", hours_old=1)
    _, b, pr = evaluate(p)
    assert pr == "HOT"


@pytest.mark.parametrize("text", [
    "Need a video editor for talking head footage for my coaching channel, $1,000 base pay.",
    "Hiring Now! Lead Video Editor (Remote) for our YouTube channel.",
    "Looking for someone for podcast editing and thumbnails, paid gig.",
])
def test_video_editing_is_out_of_scope(text):
    q, _, pr = evaluate(post(text))
    assert pr == "REJECT"


def test_relevant_service_without_d2c_context_is_only_nurture():
    p = post("Looking for an AI video agency to make a brand film for our law firm. Budget is $8k.")
    q, _, pr = evaluate(p)
    assert not q.d2c and pr == "NURTURE"
