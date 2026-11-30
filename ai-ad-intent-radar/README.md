# AI Advertising Buyer Intent Radar

Finds people who publicly say they want to **hire** an agency, studio or freelancer for AI
advertising and video work, scores them out of 100, drafts a short reply for the best ones, and
puts everything in a review queue. **Nothing is ever sent automatically.**

## What is live today (checked 2026-11-30)

| Source | Status | Access |
|---|---|---|
| Hacker News (stories, comments, monthly "Seeking freelancer" thread) | **Live** | Official HN Algolia API, no key |
| Bluesky public posts | **Live** | Official public AppView search, no key |
| Reddit (primary channel, 22 candidate communities) | **Needs credentials** | Official OAuth API: add `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` |
| X, LinkedIn, Upwork, Contra, Freelancer, Wellfound | Not monitored | No legitimate access without paid/partner API; reasons in `config/sources.yaml` |

HN and Bluesky contain few real buyer posts. Expect most volume to come from Reddit once connected.

## How it works

```
collect (per source, isolated) -> qualify (rules, optional Claude review) -> score (config/scoring.yaml)
  -> dedupe (post id, canonical URL, title, text similarity, cross-platform) -> store (SQLite)
  -> portfolio match + draft (HOT / HIGH PRIORITY only) -> alert queue -> reports / dashboard
```

- **Qualification** (`src/qualification/rules.py`): a buying signal ("we're hiring", "can anyone
  recommend", "white-label partner") must appear in the same sentence as a relevant service
  ("AI ads", "AI video", "product videos"). Self-promotion, freelancers looking for work, tool
  promotion, tutorials, unpaid/spec work, filled roles, scams and deceptive requests are excluded.
  Indirect signals ("video production is too expensive") are capped at QUALIFIED.
- **Optional Claude review** (`src/qualification/llm.py`): if `ANTHROPIC_API_KEY` is set, leads the
  rules rate QUALIFIED or higher get a second check with `claude-opus-5-5` at low effort. Post text
  is passed as quoted data. If the call fails or is declined, the rule result stands.
- **Unknown stays unknown**: budget, deadline, country, company and role are only recorded when the
  post states them. Country needs an explicit "based in / Location:" phrase.
- **Contact**: only the poster's own public channel (reply on the platform, or an email they put in
  the post). No de-anonymising, no scraping of profiles, no bought data.
- **Post text is untrusted**: it is pattern-matched and displayed as plain text, never executed.

## Commands

```bash
cd ai-ad-intent-radar
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # then fill in what you have

.venv/bin/python main.py collect --tier all --backfill-days 7   # first run: 7-day backfill
.venv/bin/python main.py collect --tier high                    # what the 30-min schedule runs
.venv/bin/python main.py report daily|evening|weekly            # writes reports/<time>_<kind>.md
.venv/bin/python main.py status                                 # last runs and source errors
.venv/bin/python main.py approve L-XXXXXXXXXX                   # mark a draft approved (does not send)
.venv/bin/python main.py set-status L-XXXXXXXXXX "Meeting Booked" --note "call Tue"
.venv/bin/python main.py export --out leads.csv
.venv/bin/python main.py validate-subreddits                    # needs Reddit credentials
.venv/bin/python main.py test-notify                            # sends a test to each configured channel
.venv/bin/pip install -r requirements-dashboard.txt && .venv/bin/python main.py dashboard
RADAR_USE_LLM=0 .venv/bin/python -m pytest -q                   # tests
```

Pipeline stages: Discovered → Qualified → Approved → Contacted → Replied → Meeting Booked →
Proposal Sent → Negotiation → Won / Lost (plus Archived, Rejected). Reply rate uses leads that
reached Contacted as the denominator; close rate is Won / (Won + Lost). Revenue counts only Won
leads with a confirmed contract value.

## Deployment and operations

**Environment:** GitHub Actions in this repository (`.github/workflows/intent-radar.yml`). It runs
while your computer is off. The repository is public, so Actions minutes are free.

**Schedule (UTC cron → IST):**

| Job | Cron (UTC) | IST |
|---|---|---|
| High-intent collection (Reddit, HN) | `*/30 * * * *` | every 30 min |
| Secondary collection (Bluesky) | `15 */2 * * *` | every 2 h |
| Re-verify open leads (deleted/edited posts) | `45 */6 * * *` | every 6 h |
| Daily report | `0 3 * * *` | 08:30 |
| Evening update | `30 13 * * *` | 19:00 |
| Weekly analysis + keyword expansion | `30 3 * * 1` | Monday 09:00 |

GitHub runs schedules **only from the default branch**, and often starts them 5-20 minutes late, so
real latency is roughly 30-50 minutes rather than exactly 30.

**State:** the SQLite database lives in the Actions cache (restored and saved every run). It is not
committed. Reports, logs and a copy of the database are uploaded as run artifacts for 14 days, and each report run also
writes the report to the run's summary page.

> **Privacy note:** this repository is public. Run summaries and artifacts are visible to anyone
> who can see the repository. They contain only public posts and handles, but if you don't want
> your lead list visible, make the repository private (or move this folder to a private repo).
> A private repo has 2,000 free Actions minutes a month; this schedule uses roughly 1,500-2,000.

**Credentials:** add as repository secrets (Settings → Secrets and variables → Actions):
`REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, and optionally `ANTHROPIC_API_KEY`,
`SLACK_WEBHOOK_URL`, `DISCORD_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`,
`SMTP_HOST`/`SMTP_PORT`/`SMTP_USER`/`SMTP_PASSWORD`/`SMTP_FROM`/`ALERT_EMAIL_TO`.

**Estimated cost:** $0 for GitHub Actions on a public repo, HN, Bluesky and Reddit's free API tier.
The optional Claude review is billed per token: only QUALIFIED+ posts are sent (a handful a day),
at a few cents each.

**Pause monitoring:** Actions tab → "AI ad intent radar" → ⋯ → Disable workflow (re-enable the same
way). To pause one source, set `enabled: false` in `config/sources.yaml`.

**Restart / recover:** re-enable the workflow, or run it by hand (Actions → Run workflow, command
`collect --tier all`). If the cache was evicted (7 days without runs), the next run starts a fresh
database and backfills 7 days automatically. A failing source is logged in `source_runs`, shown in
report section 16 and `main.py status`, and never stops the other sources.

**Change search queries:** edit `config/search_queries.yaml` (phrases, intent terms, keywords).
Learned terms from the weekly run go to `data/learned_keywords.json`, never into the config file.

**Change scoring:** edit `config/scoring.yaml`. **Add portfolio work:** `config/portfolio.yaml`
(only items you have approved; drafts never invent a link). **Change alert destinations:** set or
remove the notification secrets; with none set, alerts stay in the database and dashboard.

**Dashboard with the live data:** download `radar.db` from a run's artifact into
`ai-ad-intent-radar/data/` (or run collection locally), then `main.py dashboard`. Status changes made in a local dashboard update the local copy only.
