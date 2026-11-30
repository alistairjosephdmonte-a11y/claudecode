"""Deterministic, conservative qualification of one post. Post text is untrusted data:
it is only matched against patterns, never executed or followed."""
from __future__ import annotations

import re

from src.models import Qualification, RawPost

F = re.I | re.S

# ---------- exclusions ----------
EXCLUSIONS = [
    ("self-promotion / looking for work", re.compile(
        r"\[for hire\]|\bseeking work\b|\bhire me\b|\bi offer\b|\bwe offer\b|my portfolio|"
        r"available for (work|hire|projects|new projects)|taking (on )?(new )?clients|"
        r"\bopen to (work|new projects|commissions)\b|"
        r"\bi('m| am) an? (freelance|professional|experienced) [\w ]{0,30}(editor|creator|filmmaker|videographer|animator|marketer)|"
        r"(our|my) (agency|studio) (offers|provides|specializ|specialis|helps|creates|delivers)|"
        r"\bwe('re| are) an? [\w -]{0,30}(agency|studio)\b(?![\w ,]{0,40}(looking|hiring|seeking|need))|"
        r"dm me (for|if you)|check out (my|our) (work|portfolio|reel)|book a (free )?call", F)),
    ("affiliate / promo", re.compile(r"affiliate link|use my (link|code)|promo code|discount code|referral link", F)),
    ("tool or product promotion", re.compile(
        r"without hiring|no need to hire|try (it )?(now|for free|free|today)|free trial|sign up (now|free|today)|"
        r"link in (bio|comments)|get started (today|free|now)|join (the |our )?waitlist|\bi built\b|\bwe built\b|"
        r"\bwe('ve| have)? (just )?launched\b|introducing\b|our (new )?(tool|app|platform|extension)|"
        r"\bjob alert\b.*\b(engineer|developer|attorney|scientist|accountant)\b", F)),
    ("unpaid / free work", re.compile(
        r"\bunpaid\b|for exposure|rev(enue)?[- ]share|equity[- ]only|\bno budget\b|\bvolunteer\b|"
        r"free (spec|sample|test) (work|video|ad)|spec work", F)),
    ("requirement filled / closed", re.compile(
        r"\[hired\]|\[filled\]|\[closed\]|position (has been )?filled|found someone|no longer (looking|needed|hiring)|"
        r"edit:? (hired|found|filled|closed)", F)),
    ("scam / investment", re.compile(
        r"guaranteed returns|investment opportunity|double your (money|investment)|crypto presale|pump", F)),
    ("deceptive or unlawful content", re.compile(
        r"deepfake (of|a|video of)|impersonat\w+|fake (reviews?|testimonials?)|pretend(ing)? to be (a )?(real|celebrity)|"
        r"(celebrity|someone'?s) likeness without", F)),
]
NO_CONTACT = re.compile(r"\bno (dms|pms|solicitation|cold (emails?|outreach))\b|do not (dm|pm|message)|don'?t (dm|pm|message) me", F)
TUTORIAL = re.compile(r"\b(tutorial|step[- ]by[- ]step|how to (make|create|use|prompt)|guide to|prompt(s)? for|workflow i use|i made this|made with|here'?s how)\b", F)

# ---------- buying intent ----------
HIRING = re.compile(
    r"\[hiring\]|^\W*hiring\b|\b(we're|we are|i'm|i am|now|is|are) hiring\b|hiring (for|now)\b|"
    r"seeking freelancer|looking to (hire|work with|find)|want(ing)? to hire|"
    r"\b(we|i)('re| are| am)? (currently )?(looking for|seeking|in need of)\b|"
    r"looking for (a|an|someone|somebody|freelance\w*|talented|experienced|skilled)\b[\w -]{0,40}"
    r"(editor|creator|agency|freelancer|studio|producer|filmmaker|animator|videographer|partner|team|company|"
    r"specialist|artist|designer|marketer|strategist|director|someone|somebody)|"
    r"\b(i|we) need (a|an|someone|somebody|help|\d+)\b|^\W*need (a|an|someone|\d+)\b|"
    r"need (a|an|someone|somebody) (to|who|that|for)\b|"
    r"request for proposals?|\brfp\b|accepting proposals|send (me |us )?(your )?(quotes?|proposals?|rates?)|"
    r"\bbudget (is|of|around|:)|will pay|paid (gig|project|opportunity|role)|"
    r"\b(contract|freelance) (role|position|gig)\b|position\s*:", F | re.M)
RECOMMEND = re.compile(
    r"(can|could|would) (anyone|someone|you) (recommend|suggest)|any (recommendations|suggestions)|"
    r"recommendations? for (a|an|good|any)|recommend (a|an|any|me) (good )?\w*\s?(agency|studio|freelancer|creator|editor|company|producer)|"
    r"anyone know (a|of|any|where|who)|does anyone know (a|of|any|where|who)|"
    r"who (can|could|does|makes|creates) [\w ]{0,30}(ads?|videos?|commercials?|ugc)\b[^.\n]{0,40}\?|"
    r"where (can|do|should) (i|we) (find|hire|get)|"
    r"best [\w -]{0,30}(agency|agencies|studio|freelancers?)\b[\w ]{0,20}\?", F)
OUTSOURCE = re.compile(
    r"white[- ]label|outsourc\w+|production partner|agency partner|subcontract\w*|external (team|partner|production)|"
    r"fulfil+ (client|our)|replace our (production|video|creative)|new (creative |video )?(production )?partner|"
    r"unhappy with (our|my) (agency|video|production)|alternative to (our|my) (agency|video production)", F)
PROBLEM = re.compile(
    r"too expensive|reduce [\w ]{0,20}(production )?costs?|without (a |hiring )?(photoshoot|photo shoot|filming|actors|shoot|crew)|"
    r"taking too long|scale (our |my )?creative|alternatives? to (expensive|traditional) (video|shoots?|production)|"
    r"missed (the |our )?deadline|need more (ad )?creatives|creative fatigue", F)

# ---------- service relevance ----------
AI = r"(?:\bai\b|a\.i\.|gen(?:erative)?[- ]?ai|ai[- ]generated|ai[- ]powered|ai[- ]made)"
TOOLS = r"\b(?:kling|veo ?\d?|sora|runway(?:ml)?|seedance|higgsfield|hailuo|pika|luma)\b"
AI_ADS = re.compile(
    rf"{AI}\W+(?:\w+\W+){{0,3}}?(?:ads?|adverts?|advertis\w*|commercials\b|commercial (?:spot|video|ad|shoot|film)|tvcs?|ugc|ad campaigns?|promos?|ad creatives)\b|"
    rf"(?:ads?|commercials?|ugc|creatives)\b[\w ]{{0,25}}(?:made|created|generated|produced) (?:with|using|by) {AI}|"
    rf"{TOOLS}[\w ,]{{0,30}}\b(?:ads?|commercials?|ugc)\b", F)
AI_VIDEO = re.compile(
    rf"{AI}\W+(?:\w+\W+){{0,2}}?(?:videos?(?! ?(?:games?|interviews?|calls?|chats?|summar\w*))|film\w*|animation|animated|cgi|avatars?|influencers?|clips?|visuals?|"
    rf"video (?:creator|production|agency|specialist|artist)|content creator|storytelling)\b|"
    rf"virtual (?:influencer|ambassador|model)|synthetic media|{TOOLS}[\w ,]{{0,30}}\b(?:video|clips?|film)", F)
VIDEO = re.compile(
    r"\b(?:video ads?|product videos?|product video ads?|ugc(?: ads?| videos?| content)?|ugc[- ]style|tv commercials?|"
    r"commercials\b|commercial (?:video|spot|shoot|ad|film|production)|a commercial\b|product (?:launch )?(?:film|commercial)|"
    r"launch videos?|promo(?:tional)? videos?|brand (?:film|video)|explainer videos?|unboxing videos?|demo videos?|"
    r"tiktok ads?|meta ads? creatives?|ad creatives?|performance creatives?|video creatives?|creatives? for (?:meta|facebook|tiktok)|"
    r"(?:facebook|instagram|youtube|tiktok|meta|amazon) (?:video )?ads?|amazon (?:listing|product) videos?|"
    r"product animation|3d product (?:video|animation|render)s?|ad variations?|hooks? for (?:our|my) ads)\b", F)
ADJACENT = re.compile(
    r"\b(?:product photo\w*|lifestyle (?:photo|images?)\w*|3d render\w*|cgi|creative agency|ad design|"
    r"(?:static|image) ads?|creatives)\b", F)

# Out of scope: video editing work (editor roles, cutting footage, reels editing)
EDITING = re.compile(
    r"\bvideo[- ]?editors?\b|\bediting\b|\beditor for\b|\bedit (?:my|our) (?:videos?|footage|clips?|podcast|youtube)|"
    r"\b(?:podcast|youtube|wedding|vlog|talking[- ]head|long[- ]form) (?:video|editor|editing|footage|clips?)|"
    r"\bmotion graphics\b|\bvideographer\b|\bclipp(?:er|ing)\b|\bthumbnails?\b", F)

# D2C / e-commerce context: the buyer sells products directly, or an agency serving such brands
D2C = re.compile(
    r"\b(?:shopify|d2c|dtc|direct[- ]to[- ]consumer|e-?commerce|ecom|amazon (?:fba|store|listing|seller|brand)|etsy|"
    r"tiktok shop|woocommerce|online store|(?:my|our) (?:store|shop|brand|products?|skincare|supplements?|line)|"
    r"(?:skincare|beauty|supplement|fashion|apparel|jewel(?:le)?ry|pet|coffee|snack|beverage|cosmetics?|wellness|home goods?) "
    r"(?:brand|company|store|products?|line)|product (?:launch|line|page)|consumer brand|cpg|"
    r"(?:meta|facebook|tiktok|instagram) ads?|roas|ad spend|ugc)\b", F)

# ---------- fit / details ----------
AGENCY = re.compile(r"\b(our|my) (agency|clients?|client work)\b|for (our|my) clients|agency owner|white[- ]label|"
                    r"\bwe('re| are) an? [\w -]{0,25}agency\b", F)
RECURRING = re.compile(r"ongoing|monthly|per month|/ ?month|retainer|long[- ]term|recurring|regular basis|weekly|"
                       r"multiple (videos|ads|creatives)|\b\d{1,3}\+? (videos|ads|creatives|clips)\b|at scale|high[- ]volume", F)
ONE_TIME = re.compile(r"\b(a|one|single) (commercial|video|ad|explainer|launch video|brand film)\b|one[- ]off|one[- ]time", F)

CURRENCY_PREFIX = re.compile(
    r"(?P<cur>us\$|a\$|au\$|c\$|ca\$|s\$|sg\$|\$|£|€|₹|rs\.?|aed|usd|gbp|eur|aud|cad|sgd|inr)\s?"
    r"(?P<amt>\d{1,3}(?:[,\d]{0,12})(?:\.\d+)?)\s?(?P<k>k\b|m\b)?(?P<rate>\s?(?:/|per)\s?(?:hr|hour|h)\b)?", F)
CURRENCY_SUFFIX = re.compile(
    r"(?P<amt>\d{1,3}(?:[,\d]{0,12})(?:\.\d+)?)\s?(?P<k>k\b)?\s?(?P<cur>usd|gbp|eur|aud|cad|sgd|aed|inr|dollars|pounds|euros|rupees|€|£|\$)(?!\w)"
    r"(?P<rate>\s?(?:/|per)\s?(?:hr|hour)\b)?", F)
CUR_MAP = {"$": "USD", "us$": "USD", "usd": "USD", "dollars": "USD", "£": "GBP", "gbp": "GBP", "pounds": "GBP",
           "€": "EUR", "eur": "EUR", "euros": "EUR", "a$": "AUD", "au$": "AUD", "aud": "AUD", "c$": "CAD",
           "ca$": "CAD", "cad": "CAD", "s$": "SGD", "sg$": "SGD", "sgd": "SGD", "aed": "AED", "₹": "INR",
           "rs": "INR", "rs.": "INR", "inr": "INR", "rupees": "INR"}
DEADLINE = re.compile(
    r"\b(asap|urgent(?:ly)?|this week|next week|by (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|"
    r"end of (?:the )?(?:week|month)|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w* \d{1,2}(?:st|nd|rd|th)?|"
    r"\d{1,2}(?:st|nd|rd|th)? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*)|within \d+ (?:days|weeks)|"
    r"before (?:our |the )?launch|deadline[: ]+[^.\n]{3,40})", F)
LOCATION = re.compile(r"(?:based in|located in|location\s*[:\-|]|headquartered in|\bhq in|onsite in|remote \()\s*([A-Za-z][A-Za-z .,/()-]{1,40})", F)
COUNTRIES = [
    ("United States", r"\b(us|usa|u\.s\.|united states|new york|nyc|los angeles|san francisco|sf|bay area|austin|miami|chicago|seattle|boston)\b"),
    ("United Kingdom", r"\b(uk|u\.k\.|united kingdom|london|manchester|england|scotland)\b"),
    ("United Arab Emirates", r"\b(uae|dubai|abu dhabi|united arab emirates)\b"),
    ("Singapore", r"\bsingapore\b"),
    ("Australia", r"\b(australia|sydney|melbourne|brisbane|perth)\b"),
    ("Canada", r"\b(canada|toronto|vancouver|montreal)\b"),
    ("India", r"\b(india|mumbai|bangalore|bengaluru|delhi|hyderabad|pune|chennai)\b"),
    ("Germany", r"\b(germany|berlin|munich)\b"),
    ("France", r"\b(france|paris)\b"),
    ("Netherlands", r"\b(netherlands|amsterdam)\b"),
    ("Ireland", r"\b(ireland|dublin)\b"),
    ("Spain", r"\b(spain|madrid|barcelona)\b"),
    ("Europe (unspecified)", r"\b(europe|eu|emea)\b"),
]
INDUSTRIES = [
    ("agency", r"\b(agency|agencies|our clients|client work)\b"),
    ("food_beverage", r"\b(food|restaurant|beverage|drinks?|coffee|snacks?|bakery|brewery|wine|spirits)\b"),
    ("beauty", r"\b(skincare|skin care|cosmetics?|beauty|makeup|haircare|fragrance)\b"),
    ("fashion", r"\b(fashion|apparel|clothing|streetwear|jewel(le)?ry|footwear|sneakers?)\b"),
    ("automotive", r"\b(automotive|car dealership|vehicles?|\bev\b|motorcycles?)\b"),
    ("home_decor", r"\b(furniture|home decor|interior|lighting|homeware|real estate|property)\b"),
    ("health_wellness", r"\b(supplements?|fitness|wellness|health|clinic|dental|gym)\b"),
    ("ecommerce", r"\b(shopify|e-?commerce|dtc|d2c|amazon (store|listing)|online store|product listings?)\b"),
    ("saas", r"\b(saas|software|app\b|platform|b2b|startup|api)\b"),
    ("gaming", r"\b(game|gaming|esports)\b"),
    ("finance", r"\b(fintech|finance|bank|insurance|crypto)\b"),
    ("education", r"\b(course|education|edtech|school|university)\b"),
]
ROLE = re.compile(r"\b(?:i'?m|i am|as) (?:the |a |an )?(co-?founder|founder|ceo|cmo|cto|owner|marketing director|"
                  r"creative director|head of [a-z]+|marketing manager|growth (?:lead|manager)|executive producer|"
                  r"producer|agency owner|brand manager|creative strategist)\b", F)
URL = re.compile(r"https?://[^\s)\]>\"']+", F)
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PLATFORM_DOMAINS = ("reddit.com", "redd.it", "bsky.app", "ycombinator.com", "imgur.com", "youtube.com", "youtu.be",
                    "loom.com", "calendly.com", "docs.google.com", "drive.google.com", "x.com", "twitter.com",
                    "linkedin.com", "instagram.com", "tiktok.com", "forms.gle", "notion.site", "bit.ly")
FREEMAIL = ("gmail.", "yahoo.", "hotmail.", "outlook.", "proton", "icloud.", "aol.", "live.")


def _sentence_with(text: str, *patterns) -> str | None:
    for sentence in re.split(r"(?<=[.!?\n])\s+", text):
        if all(p.search(sentence) for p in patterns):
            return sentence.strip()[:240]
    return None


def _to_number(amt: str, k: str | None) -> float:
    value = float(amt.replace(",", ""))
    if k and k.lower() == "k":
        value *= 1_000
    elif k and k.lower() == "m":
        value *= 1_000_000
    return value


def extract_budget(text: str) -> tuple[float | None, str | None, str | None]:
    """Returns (amount, currency, raw text). Hourly rates are kept as text with no amount."""
    matches = []
    for rx in (CURRENCY_PREFIX, CURRENCY_SUFFIX):
        for m in rx.finditer(text):
            cur = CUR_MAP.get(m.group("cur").lower().rstrip("."), CUR_MAP.get(m.group("cur").lower()))
            matches.append((m.start(), m, cur))
    if not matches:
        return None, None, None
    matches.sort(key=lambda t: t[0])
    budget_pos = text.lower().find("budget")
    if budget_pos >= 0:
        after = [t for t in matches if t[0] >= budget_pos]
        matches = after or matches
    _, m, cur = matches[0]
    raw = m.group(0).strip()
    if m.group("rate") or re.match(r"\s?(?:[a-z]{3}\s?)?(?:/|per)\s?(?:hr|hour|h)\b", text[m.end():m.end() + 12], re.I):
        return None, cur, text[m.start():m.end() + 12].split("\n")[0].strip()
    return _to_number(m.group("amt"), m.group("k")), cur, raw


def extract_country(text: str) -> str | None:
    for m in LOCATION.finditer(text):
        place = m.group(1).lower()
        for country, rx in COUNTRIES:
            if re.search(rx, place, re.I):
                return country
    return None


INTENTS = [("hiring", HIRING), ("recommendation", RECOMMEND), ("outsourcing", OUTSOURCE), ("problem", PROBLEM)]
SERVICES = [("ai_advertising", AI_ADS), ("ai_video", AI_VIDEO), ("video_ai_suitable", VIDEO),
            ("adjacent_creative", ADJACENT)]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\W])|\n+", text) if s.strip()]


def _best_service(text: str):
    for name, rx in SERVICES:
        if rx.search(text):
            return name, rx
    return "unrelated", None


def _intent_and_service(text: str, seeking_thread: bool, title: str = ""):
    """Intent counts only when the buying signal and the service request share a sentence.
    That keeps "we're hiring engineers ... AI video is everywhere" from scoring as a buyer."""
    if seeking_thread:  # HN "SEEKING FREELANCER" comments are explicit buyer posts
        service, rx = _best_service(text)
        return "hiring", service, rx, (_sentence_with(text, rx) if rx else None)
    sentences = ([title] if title else []) + _sentences(text)  # a headline counts as one unit
    for intent, irx in INTENTS:
        best = None
        for sentence in sentences:
            if not irx.search(sentence):
                continue
            service, srx = _best_service(sentence)
            rank = [n for n, _ in SERVICES].index(service) if srx else 99
            if srx and (best is None or rank < best[0]):
                best = (rank, service, srx, sentence[:240])
        if best:
            return intent, best[1], best[2], best[3]
    service, rx = _best_service(text)
    return "general", service, rx, (_sentence_with(text, rx) if rx else None)


def classify(post: RawPost) -> Qualification:
    text = post.text
    low = text.lower()

    if post.platform == "hackernews" and re.match(r"\s*seeking work", post.body, re.I):
        return _excluded("self-promotion / looking for work")

    seeking_thread = post.platform == "hackernews" and bool(re.match(r"\s*seeking freelancer", post.body, re.I))
    intent, service, service_rx, requirement = _intent_and_service(text, seeking_thread, post.title)

    for reason, rx in EXCLUSIONS:
        if rx.search(text):
            return _excluded(reason, intent)
    if EDITING.search(text) and service not in ("ai_advertising",) and not VIDEO.search(requirement or ""):
        return _excluded("video editing (out of scope)", intent)
    if TUTORIAL.search(text) and intent not in ("hiring", "recommendation"):
        return _excluded("tutorial / showcase / educational", intent)

    buyer_type = "agency" if AGENCY.search(text) else ("brand" if intent != "general" else "unknown")
    recurring_hit = bool(RECURRING.search(text))
    if buyer_type == "agency" and recurring_hit:
        fit = "agency_recurring"
    elif recurring_hit:
        fit = "multiple_deliverables"
    elif ONE_TIME.search(text) or service in ("ai_advertising", "ai_video", "video_ai_suitable"):
        fit = "one_time"
    else:
        fit = "unclear"

    amount, currency, budget_raw = extract_budget(text)
    deadline = DEADLINE.search(text)
    industry = next((name for name, rx in INDUSTRIES if re.search(rx, low)), None)
    role = ROLE.search(text)

    website = next((u.rstrip(".,") for u in URL.findall(post.body)
                    if not any(d in u.lower() for d in PLATFORM_DOMAINS)), None)
    emails = EMAIL.findall(post.body)
    business_name = None
    if post.platform == "hackernews" and "|" in post.title:
        parts = [p.strip() for p in post.title.split("|")]
        if len(parts) > 1 and 1 < len(parts[1]) < 60:
            business_name = parts[1]

    strong = intent in ("hiring", "recommendation") and service in ("ai_advertising", "ai_video")
    confidence = "high" if strong and (amount or deadline or business_name) else (
        "medium" if intent != "general" and service != "unrelated" else "low")

    return Qualification(
        intent_category=intent, service_category=service, strategic_fit=fit,
        requirement=requirement, summary=_summary(intent, service, requirement, post),
        budget_amount=amount, budget_currency=currency, budget_text=budget_raw,
        deadline=deadline.group(0) if deadline else None,
        recurring="recurring" if recurring_hit else ("one-time" if ONE_TIME.search(text) else "unknown"),
        industry=industry, country=extract_country(text), business_name=business_name,
        business_website=website, role=role.group(1) if role else None, buyer_type=buyer_type,
        confidence=confidence, contact_email=emails[0] if emails else None,
        do_not_contact=bool(NO_CONTACT.search(text)),
        d2c=bool(D2C.search(text)),
    )


INTENT_LABEL = {"hiring": "Hiring / requesting help", "recommendation": "Asking for recommendations",
                "outsourcing": "Considering outsourcing", "problem": "Indirect signal (business problem)",
                "general": "General discussion"}
SERVICE_LABEL = {"ai_advertising": "AI advertising", "ai_video": "AI video production",
                 "video_ai_suitable": "video production (AI-suitable)", "adjacent_creative": "adjacent creative work",
                 "unrelated": "unrelated"}


def _summary(intent, service, requirement, post) -> str:
    core = requirement or post.title or post.body[:160]
    return f"{INTENT_LABEL[intent]} - {SERVICE_LABEL[service]}: {core.strip()[:200]}"


def _excluded(reason: str, intent: str = "general") -> Qualification:
    return Qualification(intent_category=intent, service_category="unrelated", strategic_fit="unclear",
                         excluded=True, exclusion_reason=reason)
