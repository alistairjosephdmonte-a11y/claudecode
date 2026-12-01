"""Rule-based qualification: exclusions, intent, relevance, budget, deadline, fit.

All post text is untrusted data. Nothing here executes or follows instructions found in it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from . import config
from .models import RawPost

I = re.IGNORECASE

# --------------------------------------------------------------------------- exclusions
FILLED = re.compile(r"\[(filled|closed|hired|found)\]|position (has been )?filled|\bfound (someone|a (freelancer|creator|editor|agency))\b|\bno longer (looking|hiring|needed)\b|update:?\s*(hired|found|filled)", I)
FOR_HIRE_TAG = re.compile(r"^\s*\[(for hire|offer|offering|available)\]", I)
SEEKING_WORK = re.compile(r"\bseeking work\b|\bwho wants to be hired\b|\bhire me\b|\bavailable for (new )?(work|hire|projects|freelance)\b|\bopen (to|for) (new )?(work|projects|commissions|clients)\b|\btaking (on )?(new )?clients\b|\bmy (rates|services|portfolio|reel)\b|\bcheck out (my|our) (portfolio|work|reel|services)\b|\bi(?:'m| am) an? (ai )?(video|ugc|content) (creator|editor|artist)\b.{0,80}\b(available|offering|dm me)\b", I)
SELF_PROMO = re.compile(r"\b(we|i) (offer|provide|deliver|specialise|specialize|help brands)\b.{0,80}\b(ai|video|ads|ugc|commercial)\b|\bwe(?:'re| are) an? (ai )?(video |creative |content |ad )?(agency|studio|production company)\b.{0,60}\b(offer|help|specialis|specializ|for brands)|\bbook a (free )?(call|demo)\b|\bour (services|packages|pricing)\b|\b(launched|built|made) (my|our|a) (tool|app|saas|platform)\b", I)
TUTORIAL = re.compile(r"^\s*(how (do|to|can|did)|what(?:'s| is) the best (tool|model|way)|which (tool|model|ai)|tutorial|guide|tips?\b|prompt(s)? for)|\btutorial\b|\bstep[- ]by[- ]step\b|\bwalkthrough\b|\bworkflow (breakdown|tutorial)\b", I)
UNPAID = re.compile(r"\bunpaid\b|\bfor exposure\b|\brev(enue)?[- ]?share\b|\bequity[- ]only\b|\bno budget\b|\bfree (sample|test|trial|spec)\b|\bspec work\b|\bvolunteer\b|\bcollab(oration)? (for|in exchange)\b", I)
SCAM = re.compile(r"\bcrypto\b.{0,40}\b(invest|presale|token)|\binvest (with|in) (us|me)\b|\b(double|10x) your (money|investment)\b|\bguaranteed (returns|profit)\b|\bget rich\b|\bmlm\b|\bcontact (me )?on telegram\b", I)
DECEPTIVE = re.compile(r"\bdeep ?fake\b|\bcelebrity('?s)? (face|voice|likeness)\b|\bimpersonat|\bpretend(ing)? to be\b|\bfake (review|testimonial|endorsement)s?\b|\bwithout (their|his|her) (consent|permission)\b|\bclone (a|the|someone'?s?) voice\b", I)
NO_CONTACT = re.compile(r"\bno (dms|pms|solicitation|self[- ]promo(tion)?|agencies|cold (dms|pitches|outreach))\b|\b(do not|don'?t) (dm|pm|message|contact)\b|\bnot looking for (agencies|freelancers|services)\b", I)
AFFILIATE = re.compile(r"\baffiliate (link|code|program)\b|\buse (my|code|promo)\b.{0,20}\bcode\b|\bpromo code\b|\breferral link\b|\b\d{1,2}% off\b", I)

# --------------------------------------------------------------------------- intent
ROLE_NOUNS = r"(freelancers?|agency|agencies|creators?|editors?|studio|producers?|filmmakers?|videographers?|partners?|specialists?|artists?|designers?|animators?|directors?|team|company|vendor|someone|somebody|person|people|contractors?|strategists?)"
EXPLICIT = re.compile(
    r"\[hiring\]|\[task\]|\bseeking freelancers?\b|\bwe(?:'re| are) hiring\b|\bnow hiring\b|\bi(?:'m| am) hiring\b|\bhiring (a|an|for)\b|"
    r"\blooking to (hire|commission|contract|outsource|work with)\b|"
    r"\b(looking|searching) for (a|an|some|someone|somebody|experienced|talented|skilled|reliable)\b.{0,70}\b" + ROLE_NOUNS + r"\b|"
    r"\b(need|needs|needed|require|requires|want) (a|an|someone|somebody|help from)\b.{0,60}\b(" + ROLE_NOUNS + r"|to (create|make|produce|edit|shoot|animate|design))\b|"
    r"\bseeking (a|an|experienced)\b.{0,50}\b" + ROLE_NOUNS + r"\b|"
    r"\b(request(ing)?|invite|inviting) (for )?(proposals|quotes|bids)\b|\brfp\b|\brfq\b|"
    r"\bbudget (is|of|around|approx)\b|\bwill pay\b|\bpaying \$|\bpaid (gig|project|work|role)\b|\b(dm|pm|email|message) me (with|your) (portfolio|rates|quote|reel|work)\b",
    I,
)
RECOMMEND = re.compile(
    r"\brecommend(ation)?s?\b.{0,60}\b(agency|agencies|studio|freelancer|creator|company|someone|editor|producer|filmmaker|service)|"
    r"\bany(one|body)? (know|suggest|used|use)\b.{0,60}\b(agency|studio|freelancer|creator|company|service|someone)\b|"
    r"\bwho (can|could|does|makes|creates|do you use)\b.{0,50}\b(video|ad|ads|commercial|ugc|content)\b|"
    r"\bwhere (can|do|should) (i|we) (find|hire|get)\b|\bbest (ai )?.{0,25}(agency|agencies|studio|freelancer|creator|production company)\b|"
    r"\bsuggestions? for (a|an)\b.{0,40}\b(agency|studio|freelancer|creator)",
    I,
)
OUTSOURCE = re.compile(r"\boutsourc(e|ing)\b|\bwhite[- ]?label\b|\bproduction partner\b|\bpartner (agency|studio)\b|\bsubcontract|\boverflow\b|\bfulfil+ (client|our)\b|\bexternal (team|studio|partner)\b|\bthinking (of|about) hiring\b|\bconsidering (hiring|an agency|a freelancer|outsourcing)\b", I)
PROBLEM = re.compile(r"\b(video )?production is (too )?(expensive|slow|costly)\b|\breduce (our )?(commercial |video )?production costs?\b|\bwithout (a )?(photoshoot|photo shoot|filming|shoot|actors)\b|\bscale (our )?creative( production)?\b|\bcreative fatigue\b|\bneed (more|new) (ad )?creatives\b|\bmultiple (ad )?variations\b|\bexpensive (video )?shoots?\b|\btraditional production (is|takes)\b", I)
VIDEO_DELIVERABLE = re.compile(r"\b(videos?|reels?|commercials|(tv|video|ad|product|brand|ai|\d+[- ]?(second|sec|s)) commercial|tvc|ad ?films?|animations?|animated|ugc|motion graphics|clips?|short films?|films?|filmmaking|explainers?|promos?|cgi|3d (render|animation)s?|visuali[sz]ations?|cinematic|trailers?|video ads?|vfx|video production|video services)\b", I)
SOFTWARE = re.compile(r"\b(apps?|tool|tools|integration|plugin|api|developer|software|website|automation|bot|saas|zapier|n8n|pipeline|platform)\b", I)
PROMO = re.compile(r"\b(promo|ad|ads|commercial|trailer|explainer|launch video|demo video)\b", I)
WRITING_ONLY = re.compile(r"\b(script ?writer|scriptwriting|copywrit\w*|writer|blog\w*|articles?|ghostwrit\w*)\b", I)
EDIT_ONLY = re.compile(r"\b(edit|editor|editing|edits|cut|subtitles?|captions?|thumbnails?|upload)\b", I)
CREATION = re.compile(r"\b(create|creation|creator|produce|production|generate[d]?|generation|ai|animation|animated|make|shoot|film(ing)?|cgi|3d)\b", I)
SEEKING_FREELANCER_HN = re.compile(r"^\s*seeking freelancer", I)

# --------------------------------------------------------------------------- budget / deadline
CUR_SYMBOL = {"$": "USD", "us$": "USD", "usd": "USD", "£": "GBP", "gbp": "GBP", "€": "EUR", "eur": "EUR",
              "₹": "INR", "inr": "INR", "rs": "INR", "rs.": "INR", "aed": "AED", "sgd": "SGD", "s$": "SGD",
              "a$": "AUD", "aud": "AUD", "c$": "CAD", "cad": "CAD", "dollars": "USD", "pounds": "GBP",
              "euros": "EUR", "rupees": "INR", "dirhams": "AED"}
MONEY = re.compile(
    r"(?P<cur1>us\$|s\$|a\$|c\$|\$|£|€|₹|usd|gbp|eur|inr|rs\.?|aed|sgd|aud|cad)\s?(?P<num1>\d[\d,]*(?:\.\d+)?)\s?(?P<mult1>k|m|lakhs?|l\b)?"
    r"|(?P<num2>\d[\d,]*(?:\.\d+)?)\s?(?P<mult2>k|m|lakhs?)?\s?(?P<cur2>usd|gbp|eur|inr|aed|sgd|aud|cad|dollars|pounds|euros|rupees|dirhams)\b",
    I,
)
PERIOD = re.compile(r"^\s*(?:-\s*\S+\s*)?(/\s?(hr|hour|h)\b|per hour|an hour|hourly|/\s?(mo|month)\b|per month|a month|monthly|/\s?(yr|year)\b|per year|a year|annually|salary)", I)
DEADLINE = re.compile(
    r"\b(asap|urgent(ly)?|immediately|this week|next week|by (end of )?(the )?(week|month|tomorrow|today)|"
    r"by (mon|tues|wednes|thurs|fri|satur|sun)day|within \d+ (days?|weeks?|hours?)|in \d+ (days?|weeks?)|"
    r"before (launch|black friday|cyber monday|christmas|diwali|new year|eid|q[1-4])|"
    r"by (jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]* \d{1,2}|deadline[: ]+[^.\n]{3,40})",
    I,
)

# --------------------------------------------------------------------------- fit / industry / geo
AGENCY = re.compile(r"\b(our|my) (agency|clients?|client base)\b|\bclient (work|campaigns|projects)\b|\bwhite[- ]?label\b|\bfor (our|my) clients\b|\bagency owner\b", I)
RECURRING = re.compile(r"\bongoing\b|\brecurring\b|\bretainer\b|\blong[- ]term\b|\bmonthly\b|\bper (week|month)\b|\bevery (week|month)\b|\bweekly\b|\bregular(ly)?\b|\bcontinuous(ly)?\b|\bmultiple clients\b|\bat scale\b", I)
MULTI = re.compile(r"\b([2-9]|\d{2,3})\s*(\+\s*)?([\w-]+\s+){0,3}(videos|ads|creatives|clips|spots|reels|variations|assets)\b|\bseries of\b|\bmultiple (videos|ads|creatives)\b|\bseveral (videos|ads)\b|\bbatch\b|\bcampaign\b|\bvariations\b", I)
SINGLE = re.compile(r"\b(a|one|single) (\w+ )?(video|ad|commercial|spot|launch video|promo|explainer|reel)\b", I)
FREELANCE_JOB = re.compile(r"\b(freelance|contract|contractor|part[- ]time|project[- ]based|gig|temporary|per project)\b", I)

INDUSTRIES = {
    "beauty & personal care": r"skin ?care|haircare|hair care|cosmetic|beauty|makeup|serum|shampoo|fragrance|perfume",
    "fashion & apparel": r"fashion|apparel|clothing|streetwear|footwear|sneaker|shoes",
    "jewellery & accessories": r"jewel|watch(es)?\b|accessor",
    "food & beverage": r"\bfood\b|beverage|drink|coffee|tea\b|restaurant|snack|brewery|wine|beer",
    "health & wellness": r"supplement|wellness|vitamin|nutrition|fitness|gym|protein",
    "home & lifestyle": r"home decor|furniture|interior|lighting|bedding|mattress|kitchen",
    "real estate": r"real estate|property|properties|realtor",
    "automotive": r"\bcar(s)?\b|automotive|vehicle|\bev\b|motorcycle",
    "SaaS & software": r"\bsaas\b|software|\bapp\b|platform|startup",
    "e-commerce / D2C": r"e-?commerce|shopify|\bd2c\b|\bdtc\b|amazon (store|seller|fba)|online store|product brand",
    "marketing agency": r"\bagency\b",
    "gaming & entertainment": r"gaming|\bgame\b|music|film festival|entertainment",
    "travel & hospitality": r"travel|hotel|hospitality|tourism|resort",
    "finance": r"fintech|finance|bank|insurance|crypto",
    "education": r"education|edtech|course|academy",
    "pets": r"\bpet(s)?\b|\bdog\b|\bcat\b",
}
COUNTRIES = {
    "United States": r"\b(usa|u\.s\.|united states|us-based|us based|new york|los angeles|california|texas|florida|chicago|nyc)\b",
    "United Kingdom": r"\b(uk|u\.k\.|united kingdom|london|manchester|england|scotland|uk-based)\b",
    "United Arab Emirates": r"\b(uae|dubai|abu dhabi|united arab emirates)\b",
    "Singapore": r"\bsingapore\b",
    "Australia": r"\b(australia|sydney|melbourne|brisbane)\b",
    "Canada": r"\b(canada|toronto|vancouver|montreal)\b",
    "India": r"\b(india|mumbai|delhi|bangalore|bengaluru|hyderabad|pune|chennai)\b",
    "Germany": r"\b(germany|berlin|munich)\b",
    "France": r"\b(france|paris)\b",
    "Netherlands": r"\b(netherlands|amsterdam)\b",
}
GEO_CONTEXT = re.compile(r"\b(based in|located in|we are in|we're in|our (office|company|brand|store) is in|from)\s+(the\s+)?([^.,;\n]{2,40})", I)
ROLE = re.compile(r"\b(?:i(?:'m| am)|as) (?:the |a |an )?(founder|co-?founder|ceo|cmo|marketing (?:director|manager|lead)|creative director|head of (?:marketing|growth|creative|production)|brand manager|agency owner|executive producer|producer|growth (?:lead|manager|marketer)|performance marketer|e-?commerce (?:manager|owner)|store owner|business owner)\b", I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
EMAIL_INVITE = re.compile(r"\b(email|e-mail|send|reach (me|us)|contact (me|us))\b", I)
URL = re.compile(r"https?://[^\s)\]]+", I)
NON_BUSINESS_HOSTS = ("reddit.com", "redd.it", "imgur", "youtube.com", "youtu.be", "ycombinator.com",
                      "twitter.com", "x.com", "instagram.com", "tiktok.com", "linkedin.com", "google.com",
                      "drive.google", "docs.google", "remoteok.com", "remotive.com", "facebook.com")


def _kw_regex(words: list[str]) -> re.Pattern:
    parts = sorted({re.escape(w) for w in words if w}, key=len, reverse=True)
    return re.compile(r"(?<![\w-])(" + "|".join(parts) + r")(?![\w-])", I) if parts else re.compile(r"(?!x)x")


@dataclass
class Signals:
    exclusion: Optional[str] = None
    intent_category: str = "general"
    intent_points: int = 0
    relevance_category: str = "unrelated"
    relevance_points: int = 0
    matched_terms: list[str] = field(default_factory=list)
    budget_text: Optional[str] = None
    budget_amount: Optional[float] = None
    currency: Optional[str] = None
    budget_usd: Optional[float] = None
    budget_period: Optional[str] = None
    deadline: Optional[str] = None
    fit_points: int = 2
    engagement: str = "unknown"
    industry: Optional[str] = None
    country: Optional[str] = None
    role: Optional[str] = None
    website: Optional[str] = None
    contact_email: Optional[str] = None
    excerpt: str = ""
    requirement: str = ""
    confidence: str = "low"
    notes: list[str] = field(default_factory=list)


class Qualifier:
    def __init__(self, scoring: dict | None = None, queries: dict | None = None):
        self.scoring = scoring or config.load("scoring")
        q = queries or config.load("search_queries")
        kw = q.get("service_keywords", {})
        self.re_ai_ads = _kw_regex(kw.get("ai_advertising", []) + kw.get("learned", []))
        self.re_ai_video = _kw_regex(kw.get("ai_video", []))
        self.re_tools = _kw_regex(kw.get("ai_tools", []))
        self.re_video = _kw_regex(kw.get("video_production", []))
        self.re_adjacent = _kw_regex(kw.get("adjacent", []))
        self.re_ads_ctx = re.compile(r"\b(ads?|advert\w*|commercials|(tv|video|ad|product|brand|ai|\d+[- ]?(second|sec|s)) commercial|campaigns?|ugc|brand(s|ing)?|marketing|product (video|film|shot)s?|creatives?)\b", I)
        self.re_ai = re.compile(r"\b(ai|a\.i\.|gen ?ai|generative)\b", I)

    # --------------------------------------------------------------- public
    def analyse(self, post: RawPost) -> Signals:
        title, body = post.title or "", post.body or ""
        text = f"{title}\n{body}"
        s = Signals()
        s.exclusion = self._exclusion(post, title, text)
        self._intent(post, title, text, s)
        # Job descriptions are mostly company boilerplate: judge relevance on the title and tags,
        # and take pay only from the structured salary fields.
        job_title = title.split(f" at {post.company}")[0] if post.company else title
        rel_text = f"{job_title} {post.extra.get('job_type') or ''}" if post.kind == "job" else text
        self._relevance(rel_text, s, post)
        self._budget("" if post.kind == "job" else text, s, post)
        m = DEADLINE.search(text)
        s.deadline = m.group(0).strip() if m else ("marked urgent on platform" if post.extra.get("urgent") else None)
        self._fit(text, s)
        s.industry = self._industry(text)
        s.country = self._country(post, text)
        r = ROLE.search(text)
        s.role = r.group(1) if r else None
        s.website = self._website(text)
        s.contact_email = self._email(text)
        s.excerpt = self._excerpt(title, body)
        s.requirement = self._requirement(s)
        s.confidence = ("high" if s.intent_points >= 25 and s.relevance_points >= 20
                        else "medium" if s.intent_points >= 20 or s.relevance_points >= 20 else "low")
        return s

    # --------------------------------------------------------------- pieces
    def _exclusion(self, post: RawPost, title: str, text: str) -> Optional[str]:
        if post.extra.get("removed"):
            return "post removed"
        if FILLED.search(text):
            return "requirement already filled"
        if DECEPTIVE.search(text):
            return "deceptive impersonation / unauthorised likeness"
        if SCAM.search(text):
            return "likely scam / unverified investment"
        if FOR_HIRE_TAG.search(title):
            return "freelancer offering services ([For Hire])"
        strong_hiring = bool(EXPLICIT.search(text)) or post.kind in ("job", "project") or bool(SEEKING_FREELANCER_HN.search(post.body or ""))
        if not strong_hiring and SEEKING_WORK.search(text):
            return "freelancer looking for work"
        if not strong_hiring and SELF_PROMO.search(text):
            return "self-promotion of services"
        if AFFILIATE.search(text) and not strong_hiring:
            return "affiliate / tool promotion"
        if UNPAID.search(text):
            return "unpaid / free speculative work"
        if NO_CONTACT.search(text):
            return "post prohibits commercial contact"
        if not strong_hiring and not RECOMMEND.search(text) and TUTORIAL.search(title):
            return "tutorial / educational discussion"
        return None

    def _intent(self, post: RawPost, title: str, text: str, s: Signals) -> None:
        pts = self.scoring["buying_intent"]
        if post.kind == "job":
            if FREELANCE_JOB.search(f"{title} {post.extra.get('job_type') or ''}"):
                s.intent_category, s.intent_points = "explicit_hiring", pts["explicit_hiring"]
            else:
                s.intent_category, s.intent_points = "in_house_hiring", pts["business_problem"]
                s.notes.append("Full-time in-house role: pitch as interim / overflow production partner")
            return
        if post.kind == "project":   # a posted project on a freelance marketplace is a buyer request
            s.intent_category, s.intent_points = "explicit_hiring", pts["explicit_hiring"]
            return
        if post.platform == "hackernews" and SEEKING_FREELANCER_HN.search(post.body or ""):
            s.intent_category, s.intent_points = "explicit_hiring", pts["explicit_hiring"]
        elif EXPLICIT.search(text):
            s.intent_category, s.intent_points = "explicit_hiring", pts["explicit_hiring"]
        elif RECOMMEND.search(text):
            s.intent_category, s.intent_points = "recommendation_request", pts["recommendation_request"]
        elif OUTSOURCE.search(text):
            s.intent_category, s.intent_points = "considering_outsourcing", pts["considering_outsourcing"]
        elif PROBLEM.search(text):
            s.intent_category, s.intent_points = "business_problem", pts["business_problem"]
        else:
            s.intent_category, s.intent_points = "general", pts["general_discussion"]

    def _relevance(self, text: str, s: Signals, post: RawPost) -> None:
        pts = self.scoring["service_relevance"]
        skills = " ".join(post.extra.get("skills") or [])
        marketplace = post.kind in ("project", "job")
        # What is actually being bought: the title (plus skill tags) for marketplace listings,
        # whose long descriptions are often boilerplate; the whole post otherwise.
        focus = post.title if marketplace else text   # category tags alone don't make a video brief
        ai_text = f"{post.title} {skills} {(post.body or '')[:400]}" if marketplace else text

        ads = {m.group(0).lower() for m in self.re_ai_ads.finditer(text)}
        aiv = {m.group(0).lower() for m in self.re_ai_video.finditer(ai_text)}
        tools = {m.group(0) for m in self.re_tools.finditer(ai_text)}
        video = {m.group(0).lower() for m in self.re_video.finditer(text)}
        adj = {m.group(0).lower() for m in self.re_adjacent.finditer(text)}
        ads_ctx = bool(self.re_ads_ctx.search(focus))
        has_ai = bool(self.re_ai.search(ai_text)) or "AI Content Creation" in skills
        deliverable = bool(VIDEO_DELIVERABLE.search(focus))
        edit_only = bool(EDIT_ONLY.search(post.title)) and not CREATION.search(f"{post.title} {(post.body or '')[:300]}")
        writing_only = bool(WRITING_ONLY.search(post.title))
        software = bool(SOFTWARE.search(post.title)) and not PROMO.search(post.title)
        s.matched_terms = sorted(ads | aiv | tools | video)[:12]

        if not deliverable:
            cat = "adjacent_creative" if (adj or video or ads or aiv) else "unrelated"
        elif software:
            cat = "adjacent_creative"
            s.notes.append("Software/tool build - not production")
        elif writing_only:
            cat = "adjacent_creative"
            s.notes.append("Writing role - not production")
        elif edit_only:
            cat = "adjacent_creative"
            s.notes.append("Editing of supplied footage - not AI production")
        elif (ads and not marketplace) or ((aiv or tools or has_ai) and ads_ctx):
            cat = "exact_ai_advertising"
        elif aiv or tools or has_ai:
            cat = "ai_video_production"
        elif ads_ctx or video:
            cat = "commercial_video_ai_suitable"
        else:
            cat = "adjacent_creative"
        if cat == "adjacent_creative" and adj:
            s.matched_terms = sorted(adj | video)[:6]
        s.relevance_category, s.relevance_points = cat, pts[cat]

    def _budget(self, text: str, s: Signals, post: RawPost) -> None:
        best = None
        for m in MONEY.finditer(text):
            cur = (m.group("cur1") or m.group("cur2") or "").lower()
            num = m.group("num1") or m.group("num2")
            mult = (m.group("mult1") or m.group("mult2") or "").lower()
            try:
                amount = float(num.replace(",", ""))
            except ValueError:
                continue
            if mult == "k":
                amount *= 1_000
            elif mult == "m":
                amount *= 1_000_000
            elif mult.startswith("l"):
                amount *= 100_000
            if amount < 20 or amount > 2_000_000:
                continue   # tiny numbers are noise; huge ones are funding rounds/revenue, not budgets
            tail = text[m.end(): m.end() + 30]
            pm = PERIOD.match(tail)
            period = None
            if pm:
                p = pm.group(1).lower()
                period = ("hourly" if "h" in p and "month" not in p and "mo" not in p and "year" not in p and "yr" not in p and "salary" not in p
                          else "monthly" if "mo" in p else "annual")
            currency = CUR_SYMBOL.get(cur, "USD")
            usd = amount * self.scoring["fx_to_usd"].get(currency, 1.0)
            if best is None or usd > best[3]:
                best = (m.group(0).strip(), amount, currency, usd, period)
        if best is None and post.kind == "project" and (post.extra.get("budget_max") or post.extra.get("budget_min")):
            lo, hi, cur = post.extra.get("budget_min"), post.extra.get("budget_max"), post.extra.get("currency") or "USD"
            amount = float(hi or lo)
            period = "hourly" if post.extra.get("project_type") == "hourly" else None
            rate = self.scoring["fx_to_usd"].get(cur, None)
            usd = amount * rate if rate else None
            text_b = f"{cur} {lo:g}-{hi:g}" if lo and hi else f"{cur} {amount:g}"
            best = (text_b + (" /hr" if period else " fixed"), amount, cur, usd if usd is not None else 0.0, period)
            if usd is None:
                s.notes.append(f"Currency {cur} has no FX rate configured; budget not banded")
                best = (best[0], amount, cur, None, "unbanded")
        if best is None and post.kind == "job":
            lo, hi = post.extra.get("salary_min"), post.extra.get("salary_max")
            if hi or lo:
                best = (f"${lo or '?'}-${hi or '?'} (listed salary)", float(hi or lo), "USD", float(hi or lo), "annual")
        if best:
            s.budget_text, s.budget_amount, s.currency, s.budget_usd, s.budget_period = best

    def _fit(self, text: str, s: Signals) -> None:
        pts = self.scoring["strategic_fit"]
        if AGENCY.search(text) and (RECURRING.search(text) or OUTSOURCE.search(text)):
            s.fit_points, s.engagement = pts["agency_recurring"], "recurring"
        elif MULTI.search(text) or RECURRING.search(text):
            s.fit_points = pts["brand_multiple_deliverables"]
            s.engagement = "recurring" if RECURRING.search(text) else "one-time"
        elif SINGLE.search(text) or s.intent_points >= 25:
            s.fit_points, s.engagement = pts["one_time_assignment"], "one-time"
        else:
            s.fit_points, s.engagement = pts["unclear"], "unknown"

    @staticmethod
    def _industry(text: str) -> Optional[str]:
        best, hits = None, 0
        for name, pat in INDUSTRIES.items():
            n = len(re.findall(pat, text, I))
            if n > hits:
                best, hits = name, n
        return best

    @staticmethod
    def _country(post: RawPost, text: str) -> Optional[str]:
        candidates = [post.location or ""]
        candidates += [m.group(4) for m in GEO_CONTEXT.finditer(text)]
        for chunk in candidates:
            for name, pat in COUNTRIES.items():
                if chunk and re.search(pat, chunk, I):
                    return name
        return None

    @staticmethod
    def _website(text: str) -> Optional[str]:
        for url in URL.findall(text):
            if not any(h in url.lower() for h in NON_BUSINESS_HOSTS):
                return url.rstrip(".,")
        return None

    @staticmethod
    def _email(text: str) -> Optional[str]:
        m = EMAIL.search(text)
        if m and EMAIL_INVITE.search(text[max(0, m.start() - 80): m.start()]):
            return m.group(0).rstrip(".,")
        return None

    @staticmethod
    def _excerpt(title: str, body: str) -> str:
        text = re.sub(r"\s+", " ", body).strip()
        for pat in (EXPLICIT, RECOMMEND, OUTSOURCE, PROBLEM):
            m = pat.search(text)
            if m:
                start = max(0, text.rfind(".", 0, m.start()) + 1)
                return text[start: start + 280].strip()
        return (text or title)[:280]

    @staticmethod
    def _requirement(s: Signals) -> str:
        label = {"explicit_hiring": "Hiring", "recommendation_request": "Seeking recommendations for",
                 "considering_outsourcing": "Considering outsourcing", "business_problem": "Problem around",
                 "in_house_hiring": "In-house role for", "general": "Discussion of"}[s.intent_category]
        terms = ", ".join(s.matched_terms[:5]) or "creative services"
        return f"{label}: {terms}"
