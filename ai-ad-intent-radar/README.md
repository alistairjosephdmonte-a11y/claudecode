# AI Advertising Buyer Intent Radar

Finds people and companies who have **publicly said they want to hire** someone for AI advertising
and video production. It scores each post against a configurable rubric, drafts outreach for the
best ones into an approval queue, and reports daily and weekly.

Nothing is ever sent automatically. Every outreach draft waits for you.

## What runs where

| Piece | Where | Status |
|---|---|---|
| Collectors, scoring, database, drafts, reports, dashboard | `ai-ad-intent-radar/` (Python 3.12+) | Built and tested (39 tests) |
| Schedule | GitHub Actions (`.github/workflows/radar.yml`): runs on GitHub's servers whether or not your computer is on | Workflow written; cron only fires once the file is on the repository's **default branch** (see Deployment) |
| Lead database | SQLite in `data/radar.db`. In Actions it is kept in the Actions cache, so it is never committed to the repo. | Working |
| Reports and dashboard | `reports/*.md`, `dashboard/index.html`. In Actions they are uploaded as run artifacts (kept 14 days). | Working |

## Sources

| Source | Access method | Status |
|---|---|---|
| **Reddit** (primary) | Official Data API, OAuth app-only | **Needs credentials.** Anonymous access is refused (HTTP 403/429), and the radar never scrapes. Add `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET`. |
| **Freelancer.com** | Official API, public read-only project search | **Live.** Every project is a posted buyer requirement with a stated budget. |
| Hacker News | Official HN Search API (Algolia) | Live; low yield for this niche |
| Remote OK | Public JSON API (attribution required, included in reports) | Live |
| Remotive | Public API (max ~4 calls/day, attribution required) | Live, throttled to every 6 h |
| X, LinkedIn, Upwork, Contra, Wellfound | No authorised free access | Not connected; listed in every report |

On first authorised run, each candidate subreddit in `config/sources.yaml` is checked for:
- **Exists and is public:** the subreddit can be read and is not private or quarantined.
- **Size:** at least 1,000 subscribers.
- **Activity:** a post within the last 14 days.
- **Not NSFW.**

Any that fail are marked removed. Results appear in `python main.py sources`.

## How a post becomes a lead

1. **Collect.** Each source runs on its own, so a failure in one never stops the others. All post text is treated as untrusted data.
2. **Exclude or flag.** These are flagged and never drafted:
   - people offering their own services: `[For Hire]` posts, job seekers, agencies advertising themselves
   - tutorials and tool questions
   - unpaid, spec-work or "for exposure" requests
   - scams
   - deepfake or impersonation requests
   - requirements already filled
   - posts that forbid commercial contact
3. **Score out of 100** (`config/scoring.yaml`). The five components are buying intent (30), service relevance (25), recency (20), commercial potential (15) and strategic fit (10).
   - **Bands:** 85+ HOT · 70+ HIGH PRIORITY · 50+ QUALIFIED · 30+ NURTURE.
   - **Two configurable guards cap a lead at 49:**
     - *Relevance gate:* the requirement is only adjacent work (copywriting, photography, store setup, editing supplied footage, software builds).
     - *Premium guard:* the stated budget is under $500 fixed or $20/h.
     - Set `enabled: false` on either guard to score purely by the rubric.
4. **Deduplicate.** By platform post ID, canonical URL, content hash, and text similarity (cross-posts are merged into one lead, and all source links are kept).
5. **Optional Claude check.** If `ANTHROPIC_API_KEY` is set, leads scoring 50+ get a second-pass "is this a buyer?" check. Model: `claude-opus-5-5` at low effort, capped at 40 calls per run.
6. **Draft outreach** for HOT and HIGH PRIORITY leads.
   - **Content:** 40–90 words, quoting the actual requirement, with the best-matching portfolio item from `config/portfolio.yaml`.
   - **Portfolio links:** a link is only inserted when that item has `permission_to_use: true` and a `public_url`. Until then the draft shows `[ADD VERIFIED PORTFOLIO LINK]`.
7. **Alert** when a lead scores 85+ and was published within the last 4 hours, once per lead.
   - **Channels:** `reports/alerts.md` always, plus Slack, Discord, Telegram or email if configured.
   - **Failures:** failed deliveries are retried on later runs, up to 5 times.

Unknown fields stay empty. Budgets, countries and roles are only recorded when the post states them.
Hourly rates and salaries are never treated as project budgets.

## Commands

```bash
cd ai-ad-intent-radar
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                 # add credentials (optional except Reddit)

python main.py run --backfill         # first run: last 7 days
python main.py run --tier high        # one high-intent cycle
python main.py report daily           # also: evening, weekly  -> reports/
python main.py dashboard              # -> dashboard/index.html (open in a browser)
python main.py sources                # source health + subreddit validation
python main.py show <lead_id>
python main.py approve <lead_id>      # moves to Approved; you send it yourself
python main.py reject <lead_id>
python main.py status <lead_id> "Contacted"            # pipeline moves are logged
python main.py status <lead_id> "Replied" [--negative]
python main.py status <lead_id> "Won" --value 4500     # confirmed revenue only
python main.py export --out leads.csv
python -m pytest -q
```

Pipeline: Discovered → Qualified → Awaiting approval → Approved → Contacted → Replied →
Meeting booked → Proposal sent → Negotiation → Won / Lost.

### Metrics
- **Reply rate** = positive replies / messages you marked `Contacted`.
- **Revenue** counts only `Won --value`. Pipeline estimates are never reported as revenue.

## Deployment (GitHub Actions)

**Schedule (UTC → IST):**
| Job | Cron (UTC) | IST |
|---|---|---|
| High-intent sources | `*/30 * * * *` | every 30 min |
| Secondary sources | `15 */2 * * *` | every 2 h |
| Daily report | `0 3 * * *` | 08:30 |
| Evening update | `30 13 * * *` | 19:00 |
| Weekly report | `30 3 * * 1` | Monday 09:00 |

GitHub can start scheduled runs several minutes late at busy times, so the real high-intent cadence is about 30–45 minutes.

**To switch the schedule on:**
1. Merge this branch into the repository's default branch. GitHub only runs `schedule:` from the default branch.
2. Add secrets under Settings → Secrets and variables → Actions:
   - `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`
   - optional: `ANTHROPIC_API_KEY`, `SLACK_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL`, `SMTP_*` + `ALERT_EMAIL_TO`
3. In the Actions tab, run "AI ad intent radar" once with mode `backfill`.

**Results:** each run's reports, dashboard and logs are attached to the run as an artifact.

**Cost:**
- GitHub Actions is free for public repositories.
- For a private repo, the free tier is 2,000 minutes/month. At about 1 minute per run, this schedule uses roughly 1,500–1,700 minutes.
- The data sources are free.
- The Claude check is optional, at most 40 short calls per run.

**Privacy:** this repository is public. Workflow logs and artifacts (reports, dashboard, CSV) of a public repo can be viewed by anyone signed in to GitHub. They contain public post data and your pipeline notes. For private pipeline data, move the radar to a **private** repository; nothing else changes.

**Pause:** Actions → AI ad intent radar → ⋯ → Disable workflow. Or set `enabled: false` per source in `config/sources.yaml`.

**Restart / recovery:**
- **Lost database:** delete the `radar-db-*` caches, then run mode `backfill` to rebuild from the last 7 days.
- **Failing source:** its error appears in that run's log, in `python main.py sources`, and in the daily report's "Source access failures" section. The other sources keep running.

**Change searches:** edit `config/search_queries.yaml` (intent phrases, keyword queries, service dictionary), `config/sources.yaml` (subreddits, Freelancer categories and keywords), or `config/scoring.yaml` (weights, bands, guards).

**Change alert destinations:** add or remove the matching secrets. `reports/alerts.md` is always written.

**Run elsewhere:** `docker build -t radar . && docker run -v $PWD/data:/app/data --env-file .env radar` runs continuously with the built-in scheduler (`python main.py serve`).

## Layout

```
config/       sources, search queries, scoring, portfolio, schedules (all YAML)
src/radar/    collectors/ (reddit, freelancer, hackernews, jobboards), qualify.py, scoring.py,
              dedup.py, llm.py, outreach.py, notify.py, pipeline.py, reporting.py, dashboard.py, db.py
tests/        39 tests: scoring, exclusions, budgets, dedup, drafts, source isolation
main.py       CLI
```
