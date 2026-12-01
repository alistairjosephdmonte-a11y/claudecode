import pytest

from conftest import NOW
from radar import scoring
from radar.qualify import Qualifier

Q = Qualifier()


def score_of(post):
    s = Q.analyse(post)
    total, breakdown = scoring.score(s, post.published_at, NOW)
    return s, total, breakdown


def test_explicit_hiring_with_budget_is_hot(make_post):
    post = make_post(
        "[Hiring] AI video creator for product commercials - $5,000 budget",
        "We're a DTC skincare brand looking for an experienced AI video creator to make 6 AI product ads "
        "for Meta and TikTok this month. Budget is $5,000. Need them by next week. DM me with your portfolio.",
        hours_old=1,
    )
    s, total, b = score_of(post)
    assert s.exclusion is None
    assert s.intent_category == "explicit_hiring" and b["buying_intent"] == 30
    assert s.relevance_category == "exact_ai_advertising" and b["service_relevance"] == 25
    assert b["recency"] == 20
    assert s.budget_usd == 5000 and b["commercial_potential"] == 12
    assert b["strategic_fit"] == 8
    assert total == 95 and scoring.priority(total, scoring.config.load("scoring")) == "HOT"
    assert s.deadline and "next week" in s.deadline.lower()
    assert s.industry == "beauty & personal care"


def test_recommendation_request(make_post):
    post = make_post("Any recommendations for an AI video agency?",
                     "Can anyone recommend an agency that makes AI commercials for e-commerce brands?", hours_old=3)
    s, total, b = score_of(post)
    assert s.intent_category == "recommendation_request" and b["buying_intent"] == 25
    assert b["recency"] == 17
    assert total >= 70


def test_agency_white_label_recurring(make_post):
    post = make_post("Looking for a white label AI video partner",
                     "Our agency needs a white-label production partner for ongoing AI video ads for our clients.",
                     hours_old=10)
    s, total, b = score_of(post)
    assert s.intent_points >= 20
    assert b["strategic_fit"] == 10 and s.engagement == "recurring"


@pytest.mark.parametrize("title,body,reason", [
    ("[For Hire] AI video editor available", "I make AI ads. Check out my portfolio.", "[For Hire]"),
    ("AI UGC ads for your brand", "We are an AI video agency and we offer AI UGC ads for brands. Book a call.", "self-promotion"),
    ("How to make AI product videos with Kling?", "What's the best workflow for AI video ads?", "tutorial"),
    ("Need AI video ads", "Looking for an AI video creator, unpaid for exposure", "unpaid"),
    ("Need a deepfake video ad", "Looking for someone to make an ad using a celebrity face without their consent", "deceptive"),
    ("[Hiring] AI video editor [FILLED]", "Update: hired, thanks all", "filled"),
    ("Need AI ad video", "Looking for an AI video creator. No agencies please, no DMs.", "prohibits"),
])
def test_exclusions(make_post, title, body, reason):
    s = Q.analyse(make_post(title, body))
    assert s.exclusion and reason.lower().split()[0].strip("[]") in s.exclusion.lower()


def test_tool_question_without_hiring_is_not_a_buyer(make_post):
    s, total, b = score_of(make_post("Runway vs Kling for AI video?", "Which gives better AI video for ads?"))
    assert total < 30


def test_unrelated_hiring_is_rejected(make_post):
    s, total, b = score_of(make_post("[Hiring] Python developer", "Looking for a backend developer, $60/hr"))
    assert b["service_relevance"] == 0 and total < 30


def test_hourly_rate_is_not_a_project_budget(make_post):
    s, total, b = score_of(make_post("[Hiring] AI video editor $40/hr", "Looking for an AI video editor at $40/hr for ads"))
    assert s.budget_period == "hourly" and b["commercial_potential"] == 5


def test_inr_lakh_budget(make_post):
    s = Q.analyse(make_post("Need an AI ad film agency", "Looking for an agency to make an AI ad film. Budget ₹5 lakh."))
    assert s.currency == "INR" and s.budget_amount == 500_000 and 5_000 < s.budget_usd < 7_000


def test_full_time_job_is_in_house_signal(make_post):
    post = make_post("[Hiring] AI Video Producer at Acme", "Full-time role producing AI video ads.",
                     platform="remoteok", source="Remote OK", kind="job", company="Acme")
    s, total, b = score_of(post)
    assert s.intent_category == "in_house_hiring" and b["buying_intent"] == 10


def test_freelance_job_is_explicit(make_post):
    post = make_post("[Hiring] Freelance AI Video Creator at Acme", "Contract role creating AI UGC ads.",
                     platform="remoteok", source="Remote OK", kind="job", company="Acme")
    s, total, b = score_of(post)
    assert s.intent_category == "explicit_hiring"


def test_recency_bands():
    cfg = scoring.config.load("scoring")
    assert [scoring.recency_points(h, cfg) for h in (1, 3, 8, 20, 50, 100)] == [20, 17, 12, 8, 4, 0]
    assert scoring.recency_class(1, cfg) == "Immediate"
    assert scoring.recency_class(200, cfg) == "Archive"


def test_country_only_when_stated(make_post):
    s = Q.analyse(make_post("Hiring AI video creator", "We're a brand based in London needing AI video ads."))
    assert s.country == "United Kingdom"
    s2 = Q.analyse(make_post("Hiring AI video creator", "We need AI video ads for our brand."))
    assert s2.country is None


def test_job_relevance_uses_title_not_company_boilerplate(make_post):
    post = make_post("[Hiring] Commercial Counsel - Germany at ElevenLabs",
                     "ElevenLabs raised $781M. We support commercial transactions and contracts for AI voice ads.",
                     platform="remoteok", source="Remote OK", kind="job", company="ElevenLabs")
    s, total, b = score_of(post)
    assert b["service_relevance"] == 0 and total < 30
    assert s.budget_text is None


def test_funding_round_is_not_a_budget(make_post):
    s = Q.analyse(make_post("Need AI video ads", "We raised $40M and need a freelancer for AI video ads"))
    assert s.budget_text is None


def test_freelancer_project_is_explicit_with_structured_budget(make_post):
    post = make_post("AI VIDEO CREATOR WANTED - 60-SECOND SMART HOME PRODUCT COMMERCIAL",
                     "Need a 60-second AI product commercial made with Kling or Veo for our smart home brand.",
                     platform="freelancer", source="Freelancer.com / Video Services", kind="project",
                     extra={"budget_min": 250.0, "budget_max": 750.0, "currency": "USD", "project_type": "fixed"})
    s, total, b = score_of(post)
    assert s.exclusion is None
    assert s.intent_category == "explicit_hiring" and b["service_relevance"] == 25
    assert s.budget_usd == 750.0 and b["commercial_potential"] == 3


def test_adjacent_marketplace_project_capped(make_post):
    post = make_post("Childcare Social Posts & Blogs", "Write social posts and blogs. AI tools welcome.",
                     platform="freelancer", kind="project",
                     extra={"budget_min": 25.0, "budget_max": 50.0, "currency": "AUD", "project_type": "hourly",
                            "skills": ["Video Services", "AI Content Creation"]})
    s, total, b = score_of(post)
    assert s.relevance_points <= 5 and total <= 49


def test_low_budget_capped(make_post):
    post = make_post("AI product video ad", "Need an AI product video ad for our brand",
                     platform="freelancer", kind="project",
                     extra={"budget_min": 30.0, "budget_max": 250.0, "currency": "USD", "project_type": "fixed"})
    s, total, b = score_of(post)
    assert total == 49 and "cap" in b


@pytest.mark.parametrize("title,expected_max", [
    ("Zapier Integration for Seedance Videos", 5),
    ("Android/iOS Video Content App", 5),
    ("Promo video for our new app", 25),
])
def test_software_builds_are_adjacent_but_app_promos_are_not(make_post, title, expected_max):
    s = Q.analyse(make_post(title, "Details inside.", platform="freelancer", kind="project"))
    assert s.relevance_points <= expected_max
    if expected_max == 25:
        assert s.relevance_points >= 15


def test_real_estate_investment_wording_is_not_a_scam(make_post):
    s = Q.analyse(make_post("Premium CGI Real Estate Video Campaigns",
                            "CGI video ads showing this luxury property as an investment opportunity.",
                            platform="freelancer", kind="project"))
    assert s.exclusion is None
