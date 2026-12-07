# Proofr Assignment: Cold-Email Tool, Plan and PRD

Dec 7, 2026 · @Annu

## TL;DR

Ship a working end-to-end flow on a real sample of 30 Indian startups by 5:30 PM, then submit by 6 PM IST. Working time from 11:00 AM is about 7 hours, so depth beats breadth: one clean flow, one honest methodology doc.

**What to build:** "Warmline", a cold-email tool for students and early engineers targeting Indian startups. Upload CV, get a ranked list of founders with a reason for each, open a profile, review a grounded email, test-send it to yourself, then track status.

**The judgment calls that win this:**

- **Explainable ranking.** Every match reason comes from a real overlap (same college, same past company, skill-to-product fit), never from LLM guesswork.
- **Grounded emails.** The LLM writes only from a facts sheet, and a post-check flags any name or number not in that sheet.
- **Safe send by design.** `SAFE_MODE=true` rewrites every recipient to your own address, so the tool cannot email a real founder during the assignment.
- **Real email-finding run.** Pattern generation plus MX and SMTP checks run on 15 to 20 real founders, with a results CSV and a per-1,000 cost.
- **Frugal.** Ollama with an open model, SQLite, a free host. Zero paid APIs.

**How it is judged** (from the brief): working flow end to end, methodology doc judgment, database and email credibility, engineering and frugality, then product thinking and UI as brownie points.

**One conflict to note:** the email says you may sign up for Mapped, but the PDF brief says do not sign up or pay. Follow the brief: landing page and product video only.

## PRD

### Problem

Students and early engineers who want to work at Indian startups send generic cold emails to the wrong people, and get no replies. They lack three things: a list of founders worth emailing, a real reason to connect with each one, and a fast way to write a short, true, personal email.

### Target user

A final-year CS student or engineer with 0 to 2 years of experience, applying to seed to Series B startups in India. Primary persona for the demo: you (SPIT, AI/ML, agentic systems).

### Goals

1. User goes from CV upload to a sent test email in under 5 minutes.
2. Each recommended person shows at least one concrete, verifiable reason for the match.
3. Each email contains zero facts that are not in the user profile or the founder record.
4. Outreach status is visible in one table.

### Non-goals (for this build)

- Sending to real founders, bulk sending, or warm-up infrastructure.
- Auth, multi-user, billing.
- Open and click tracking (pixels are unreliable and intrusive).
- Automatic reply detection through IMAP (listed as next step).
- Scraping LinkedIn or any site against its terms.

### User flow

1. **Onboard:** upload a PDF CV, answer 4 questions (target role, sectors, location preference, what you are asking for: internship or full-time).
2. **Confirm profile:** see extracted education, companies, skills, interests as editable chips. Save.
3. **Matches:** ranked list of founders with role, company, score, and 1 to 3 reason chips. Filters for sector, stage, city.
4. **Profile view:** drawer or page with the founder's background, company details, email and its confidence, and the source links.
5. **Compose:** generated email with subject. Edit inline, regenerate, see the facts used. Click "Send test to me".
6. **Track:** table of contacts with status (Drafted, Sent, Replied, Meeting, Rejected, No reply), follow-up date and notes.

### Functional requirements

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| F1 | CV upload and extraction | PDF up to 5 MB parsed to text; LLM returns valid JSON matching the profile schema; on LLM failure, a regex and skills-dictionary fallback still fills skills and education |
| F2 | Onboarding questions | 4 answers stored with the profile and used in ranking |
| F3 | Editable profile | User can add or remove any chip; edits change the next ranking |
| F4 | Founder database | At least 30 startups and 40 founders, each with a source URL; loaded from a seed CSV |
| F5 | Ranked matches | Deterministic score from 0 to 100; top 20 shown; each row has at least one reason chip tied to a real overlap |
| F6 | Profile view | Shows bio, education, past companies, company sector, stage, city, email with status (verified, catch-all, unverified) |
| F7 | Email generation | Subject plus body of 120 words or fewer; one hook, one ask; generated in under 20 s on a local 3B to 8B model |
| F8 | Grounding check | Any proper noun or number in the draft that is missing from the facts sheet is highlighted; user can regenerate or edit |
| F9 | Send | SMTP through the user's own Gmail app password from `.env`; `SAFE_MODE=true` forces the recipient to the user's address and adds a \[TEST\] prefix |
| F10 | Tracking | Status changes saved with timestamp; table sortable by status and follow-up date |
| F11 | Email finder script | CLI runs on the sample: pattern guesses, MX check, SMTP probe, catch-all test; writes a CSV with status and confidence |

### Non-functional requirements

- No API keys in the repo; `.env.example` only.
- Runs locally with one command (`docker compose up` or a `make dev`).
- Works without an LLM: template fallback for email and regex fallback for CV, so the hosted demo never breaks.
- Total running cost: Rs 0 for the demo.

### Success metrics (if this were real)

Reply rate per 100 emails sent, share of emails sent without heavy edits (edit distance), time from signup to first send, and bounce rate below 3%.

## Startup database

Curate 30 startups and 40 to 50 founders by hand from public, terms-safe sources, with a source URL on every row. The brief values a real, verified sample over a big list, so stop at 30 and spend the saved time on the email-finding run.

### Where the data comes from

| Source | What you take | Terms note |
| --- | --- | --- |
| Company websites (About, Team, Careers pages) | Founder names, roles, product, hiring status, public contact emails | Public pages; read manually, no bulk crawl |
| YC public directory or the open `yc-oss` dataset on GitHub | India-based YC startups, batch, one-liner, founders | Open dataset; check the repo licence |
| Funding news (Inc42, YourStory, Entrackr) | Recent rounds, stage, amount | Read and record facts; no scraping |
| Founder public bios (company site, personal site, conference talks) | College, past companies | Record only what is public, and keep the source link |
| GitHub org pages | Tech stack tags | Public API within rate limits |

Do not scrape LinkedIn, Tracxn or Crunchbase; their terms forbid it. Say so in the doc, because the brief checks for it.

### How you choose startups you want to work at

Score each candidate 0 or 1 on six criteria and keep those scoring 4 or more:

1. Sector fits you: AI, agentic tooling, dev tools, career or hiring tech, fintech infra.
2. Stage is seed to Series B (small enough that a cold email reaches the founder).
3. Funded or launched in the last 24 months.
4. Engineering-led product with a public tech footprint (GitHub, eng blog).
5. Hiring signal: open roles or a careers page.
6. Based in Mumbai or Bangalore, or remote-friendly.

Store the score and a one-line "why I want to work here" per company. This doubles as a ranking feature and as evidence of judgment.

### Workflow (about 75 minutes)

1. List 45 candidates from the YC dataset and funding news (15 min).
2. Apply the six criteria, keep 30 (10 min).
3. For each, open the site and founder bios; fill the CSV. Use a local LLM to turn pasted About-page text into the row schema, then check each row by eye (50 min).

### Schema

```
companies(id, name, domain, website, sector, stage, last_round, hq_city,
          founded_year, team_size_band, tech_tags[], hiring_url,
          fit_score, why_me, source_urls[])

people(id, company_id, name, role, bio, education[], past_companies[],
       city, public_profile_url, email, email_status, email_confidence,
       email_method, source_urls[])
```

`email_status` takes `verified`, `catch_all`, `unverified`, `invalid`, or `unknown`.

## Founder email finding and verification

Find emails with domain pattern evidence plus candidate generation, verify them with free DNS and SMTP checks, and send only the leftover uncertain ones to a paid verifier. Run it for real on 15 to 20 founders and put the results CSV in the repo.

### Step 1: Find

1. **Public evidence first.** Look for any published address on the domain: contact, careers or press pages, the founder's personal site, a public talk slide. One real address like `priya@acme.in` reveals the domain's pattern.
2. **Generate candidates.** For each founder, build about 8 patterns: `first@`, `first.last@`, `firstlast@`, `f.last@`, `flast@`, `first_last@`, `firstl@`, `last@`. If step 1 found the pattern, put it first.
3. **Rank candidates.** Small Indian startups use `first@` most often; order by that prior unless the domain shows otherwise.

### Step 2: Verify (free, open-source)

1. **Syntax check** with a regex.
2. **MX lookup** with `dnspython`. No MX record means the domain gets no mail, so mark it invalid.
3. **Catch-all test.** Probe one random address like `zq83kx@domain`. If the server accepts it, the domain accepts everything, so mark results `catch_all`.
4. **SMTP RCPT probe.** Connect to the MX on port 25, send `HELO`, `MAIL FROM`, `RCPT TO:<candidate>`, read the code, then `QUIT` with no message sent. Code 250 means it exists; 550 means it does not. Stop at the first 250.
5. **Score confidence.** Verified SMTP plus pattern evidence = high. Catch-all plus pattern evidence = medium. Unverified guess = low.

Tools: write a 100-line Python script with `dnspython` and `smtplib`, or self-host the open-source Reacher (`check-if-email-exists`) for the same checks.

**Practical catch:** most cloud hosts and home ISPs block outbound port 25. If yours does, run the probe from a small VPS that allows it, or document the code path, run MX and catch-all checks only, and state that limit. Microsoft 365 domains often answer unreliably, so treat them as `unknown`.

### Step 3: Check that it works without spamming

- Throttle to 1 probe every few seconds per domain, and probe each domain's catch-all only once.
- Track bounce rate on the first real sends; above 3% means pause and re-verify.
- Never send to a real founder during the assignment. The test send goes to you.

### Cost per 1,000 founders

Assumptions: 1,000 founders across about 700 domains, about 4 SMTP probes per founder on average before a hit, so about 4,700 probes. All figures are estimates to state as such in the doc.

| Item | Cost per 1,000 founders | Note |
| --- | --- | --- |
| Pattern generation, MX, syntax | Rs 0 | Runs anywhere |
| SMTP probing from a small VPS | Roughly Rs 0 to 500 | One low-end VPS month runs many thousands of probes; you pay for the IP, not per check |
| Paid verifier for the uncertain 20 to 30% (catch-all, unknown) | 200 to 300 checks at the verifier's per-check rate | Pull the current price from one verifier's pricing page before you write the number |
| Your time | About 1 hour of setup, then automated |  |

Compare this in the doc with paying a finder like Hunter or Apollo for all 1,000. The hybrid route costs a fraction because the free checks clear most addresses.

### Compliance line for the doc

Use only publicly available, business-context emails; keep volume low and personal; include an opt-out line; honour removals. Mention India's DPDP Act 2023 as the frame you would check before running this at scale.

## Matching, ranking and personalisation

Rank with a transparent weighted score, and generate each reason chip from the feature that fired. The LLM never decides who matches; it only writes the email from verified overlaps.

### Score (0 to 100)

| Feature | Weight | How it is computed |
| --- | --- | --- |
| Skill to company fit | 30 | Cosine similarity between the user's skills plus projects and the company's one-liner plus tech tags, using `all-MiniLM-L6-v2` (sentence-transformers, runs on CPU) |
| Shared college | 20 | Normalised name match (alias map: "SPIT" = "Sardar Patel Institute of Technology") |
| Shared past company | 15 | Exact or alias match on company names |
| Sector preference | 15 | Company sector in the user's chosen sectors |
| Stage and hiring signal | 10 | Stage in seed to Series B and a live careers page |
| Location fit | 5 | City matches preference, or remote |
| Email confidence | 5 | High 5, medium 3, low 0 |

Tie-break on the company `fit_score` from the database. Show the score breakdown on hover; it makes the ranking easy to defend in the walkthrough.

### Reason chips

Each fired feature maps to a template, filled from the data:

- "Both from SPIT"
- "You built multi-agent RAG; they build AI support agents" (top overlapping skill plus the company one-liner)
- "Hiring engineers, Series A, Bangalore"

### Grounded email generation

1. **Build a facts sheet:** user name, college, 2 strongest relevant projects, the ask; founder name, company, product one-liner, one recent public fact (round, launch); the top 2 overlaps.
2. **Prompt with hard rules:** use only the facts sheet; 120 words or fewer; one specific hook from the overlaps; one clear ask (a 15-minute chat or a referral to the hiring lead); no flattery adjectives; return JSON `{subject, body}`.
3. **Post-check:** extract capitalised tokens and numbers from the draft; any not in the facts sheet get highlighted, and the draft gets regenerated once. Second failure falls back to a fill-in template.
4. **User stays in control:** editable textarea, a "facts used" panel beside it, and a Regenerate button.

Model: `qwen2.5:7b-instruct` through Ollama with JSON output, or `qwen2.5:3b` on a weak laptop. Llama 3.1 8B is the alternative.

## Tech stack and architecture

One Python service with server-rendered pages: fastest to build in 7 hours, one deploy, and Python owns the parts that matter (PDF parsing, embeddings, SMTP probing).

&#91;embedded content: Architecture · 5 modules in one FastAPI app\]

The email writer is the core differentiator, so it carries the grounding post-check. MiniLM runs inside the FastAPI process; only Ollama runs as a separate local service.

### Stack

| Layer | Choice | Why |
| --- | --- | --- |
| Backend | FastAPI + SQLModel | You know it; typed models; fast |
| Frontend | Jinja templates + HTMX + Tailwind (CDN) + Alpine.js for small bits | No separate build or deploy; interactive enough for chips, drawers, inline edits |
| Database | SQLite (file in repo volume) | Zero setup; Postgres later |
| LLM | Ollama with `qwen2.5:7b-instruct` (or 3B) | Open model, local, structured JSON output, no key |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | 80 MB, CPU-fast, good enough for 30 companies |
| PDF | `pypdf` | Pure Python |
| Email verify | `dnspython` + `smtplib` (or self-hosted Reacher) | Free and open source |
| Send | `smtplib` to Gmail with an app password | User's own mailbox, so good deliverability later too |
| Run | `docker compose` (app + ollama) | One command for reviewers |
| Hosting | GitHub plus setup steps; optional Render or Hugging Face Spaces free tier in template mode | Free hosts cannot run a 7B model well, so the hosted demo uses the template fallback |

If you would rather show a React UI, swap Jinja for a Next.js frontend calling the same API, but it costs about an hour of extra wiring. Only take that trade if you are ahead at 2:45 PM.

### Data model

```
profile(id, name, email, education[], companies[], skills[],
        interests[], target_role, sectors[], location_pref, ask)
companies(...)   -- see Startup database
people(...)      -- see Startup database
matches(profile_id, person_id, score, breakdown_json, reasons[])
outreach(id, person_id, subject, body, facts_json, flags[],
         status, sent_at, follow_up_on, notes, updated_at)
```

### Routes

| Method and path | Does |
| --- | --- |
| `GET /` , `POST /onboard` | Upload CV and answers; runs extraction |
| `GET/POST /profile` | View and edit chips |
| `GET /matches` | Ranked list, with filters as query params |
| `GET /people/{id}` | Profile drawer (HTMX partial) |
| `POST /draft/{person_id}` | Generate or regenerate the email |
| `POST /send/{outreach_id}` | Test send under SAFE\_MODE |
| `GET /tracker`, `PATCH /outreach/{id}` | Table and status updates |

### Repo layout

```
warmline/
  app/
    main.py          # routes
    models.py        # SQLModel tables
    cv.py            # pdf -> text -> profile JSON (+ fallback)
    matcher.py       # features, weights, reasons
    writer.py        # facts sheet, prompt, post-check, template
    sender.py        # SMTP + SAFE_MODE
    llm.py           # Ollama client, JSON mode, timeout
    templates/       # Jinja pages and HTMX partials
  scripts/
    seed.py          # CSV -> SQLite + company embeddings
    find_emails.py   # patterns, MX, catch-all, SMTP probe
  data/
    startups.csv  people.csv  email_results.csv
  docker-compose.yml  .env.example  README.md
```

Each module is testable alone: `python -m app.cv sample.pdf`, `python -m app.matcher`, `python scripts/find_emails.py --limit 20`.

## Build plan to 6 PM

Nine blocks, with a hard feature freeze at 4:30 PM and the form submitted by 5:45 PM. Run the data curation in one terminal while a coding agent scaffolds in another.

- [ ] **11:00 to 11:30 Setup.** Repo, `.env.example`, FastAPI skeleton, SQLite models, `ollama pull qwen2.5:7b-instruct`, pip install sentence-transformers. Start the YC and news shortlist in parallel.
- [ ] **11:30 to 12:45 Database.** 30 startups and 40+ founders into `data/startups.csv` and `data/people.csv`, each with source URLs. Seed script loads them.
- [ ] **12:45 to 1:45 Onboarding and CV extraction (F1 to F3).** PDF to text with `pypdf`, LLM JSON extraction, regex fallback, editable chips page.
- [ ] **1:45 to 2:45 Matching (F5, F6).** Precompute company embeddings at seed time, score function, matches list with reason chips, profile drawer.
- [ ] **2:45 to 3:45 Compose and send (F7 to F9).** Facts sheet, prompt, post-check highlighting, editor, SMTP test send with `SAFE_MODE`. Do one real test send to yourself.
- [ ] **3:45 to 4:30 Tracker and email finder (F10, F11).** Status table; run `scripts/find_emails.py` on 15 to 20 founders, commit the results CSV. **Feature freeze at 4:30.**
- [ ] **4:30 to 5:00 Ship.** README with setup steps and screenshots, push to GitHub, deploy (see Tech stack), record a 2-minute screen video of the full flow as backup proof.
- [ ] **5:00 to 5:40 Methodology doc.** Paste the sections from this plan into a Google Doc under the brief's 9 headings, add the real email-finder results, set sharing to anyone with the link.
- [ ] **5:40 to 5:55 Submit.** Tally form: tool link, repo, doc, database note, hours spent. Open every link in an incognito window before you submit.

### Cut list, in this order, if you fall behind

1. Hosted deploy: submit the GitHub link with clear setup steps, which the brief accepts.
2. Filters on the matches page.
3. Score breakdown on hover.
4. Follow-up dates and notes in the tracker; keep status only.
5. LLM CV extraction: keep the regex and dictionary fallback plus manual chip editing.

Never cut: the end-to-end flow, the grounded email, the safe test send, the real email-finder run, the methodology doc.

## Methodology doc, submission and risks

### Methodology doc: what goes under each required heading

| Heading (brief's order) | Pull from | Must include |
| --- | --- | --- |
| Approach | TL;DR, PRD | How you read the minimal brief; the user and flow you picked; what you cut |
| Data sourcing | Startup database | Sources, the six criteria, 30 startups, why not scrape LinkedIn |
| Email-finding method | Founder email section | Real results from your run (for example: 18 founders, X verified, Y catch-all, Z unknown) and the cost table |
| Matching and personalisation | Matching section | Weight table, reason chips, facts sheet and post-check |
| Tools and AI used | Tech stack | Ollama, Qwen, MiniLM, the coding agents you used and for what |
| Tech stack and architecture | Tech stack | Diagram screenshot and the why behind each choice |
| Costs | Email cost table | Rs 0 to run the demo; per-user cost at scale (VPS, verifier, LLM hosting) |
| Limitations and trade-offs | Cut list | Port 25 limit, small DB, no reply detection, manual curation |
| Beyond the product | Below | 3 to 5 ideas with a scale plan |

### Beyond the product (brownie points)

- **Warm path finder:** rank by shared college or company alumni who already work there, and draft an intro request to them instead of the founder.
- **Proof-of-work attachment:** attach a 1-line link to a project that matches the startup's product, chosen automatically.
- **Follow-up sequences:** one polite follow-up after 4 days, generated from a new public fact, stopped on reply.
- **Reply detection** through Gmail OAuth and IMAP, updating the tracker automatically.
- **Community data flywheel:** Proofr users mark which founders replied, and that signal improves ranking for everyone. This links straight to Proofr's hiring-community model.
- **Scale plan:** Postgres plus pgvector, a job queue (RQ or Celery) for enrichment and verification, per-domain rate limits, sending through the user's own mailbox for deliverability.

### Submission checklist

- [ ] Tool link: hosted URL, or GitHub with setup steps that a fresh clone can follow
- [ ] Repo: README, `.env.example`, no secrets (run `git log -p | grep -i key` before pushing)
- [ ] Results CSV from the email-finder run in `data/`
- [ ] Methodology doc open to anyone with the link
- [ ] Database note for the form: "30 startups, 4X founders, hand-curated from company sites, YC open data and funding news; emails found by pattern plus SMTP verification"
- [ ] Hours spent, filled honestly
- [ ] All links tested in an incognito window

### Risks and fallbacks

| Risk | Fallback |
| --- | --- |
| Ollama slow or crashes on your laptop | Switch to `qwen2.5:3b`; template fallback keeps the flow working |
| Port 25 blocked | Run MX and catch-all checks only; document the SMTP code path and the limit |
| Hosting cannot run an LLM | Hosted demo runs in template mode; repo runs the full LLM path locally |
| Gmail SMTP refuses login | Use an app password with 2FA on; otherwise write the `.eml` to disk and show it |
| Data curation overruns | Stop at 20 startups at 12:45 sharp |

### Walkthrough prep (if shortlisted)

Be ready to explain: why a deterministic score instead of LLM ranking; how the post-check catches hallucinations and where it fails (paraphrased facts); why SMTP probing is unreliable on Microsoft 365 and catch-all domains; what you would build in the first 2-month sprint.
