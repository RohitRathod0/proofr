# Warmline: methodology

Warmline is a cold-email tool for students and early engineers who want to work at Indian startups. You upload a CV and get a ranked list of founders, each with a concrete reason to write. You then review a short email written only from verified facts, send a test copy to yourself, and track replies.

Repo: `warmline/` · Screenshots: `docs/screenshots/` · Data audit: `data/VERIFICATION.md`

> Draft for the submission doc. Sections marked **[fill in]** need numbers from your own machine (the email-finder run) or from you (hours, agents used).

## 1. Approach

The brief was short, so I read it as one question: can a student go from a CV to a credible, personal email to the right founder, and can I trust every step? I picked one user (a final-year CS student or engineer with 0 to 2 years of experience, targeting seed to Series B startups in India) and built one complete flow instead of many partial ones:

1. **Onboard:** upload a PDF CV and answer four questions (target role, sectors, location, internship or full-time).
2. **Confirm profile:** extracted education, companies, skills, projects and interests appear as editable chips.
3. **Matches:** the top 20 founders, each with a 0 to 100 score, a hover breakdown and one to three reason chips.
4. **Profile drawer:** background, company, email status, the score table and source links.
5. **Compose:** a grounded email of 120 words or fewer, a "facts used" panel, live highlighting of unsupported words, and Regenerate.
6. **Send:** a test send to yourself (`SAFE_MODE`), then a tracker with status, follow-up date and notes.

Three judgment calls shape the build:

- **The LLM never decides who matches.** Ranking is a deterministic, weighted score, so every reason chip traces back to a feature that fired on real data.
- **The LLM writes only from a facts sheet**, and a post-check flags any name or number that is not in it.
- **The tool cannot email a founder during the assignment.** `SAFE_MODE=true` is the default and rewrites every recipient to your own address.

**Cut on purpose:** auth and multi-user, bulk sending, open and click pixels, IMAP reply detection, and any scraping of LinkedIn or similar sites.

## 2. Data sourcing

**Sample:** 30 startups and 64 founders in `data/startups.csv` and `data/people.csv`. Every row has source URLs, `verified=yes`, a `checked_on` date and a `verification_notes` column that says what was confirmed or changed.

**Sources:** company websites and blogs (funding announcements, About pages), Y Combinator company pages, and news (TechCrunch, Inc42, YourStory, Moneycontrol, Entrackr, Economic Times). Investor portfolio pages were used for founder names and rounds. **No LinkedIn, Tracxn or Crunchbase scraping**, because their terms forbid it. Where a search surfaced an aggregator profile, I took the fact from a primary source instead or marked it unconfirmed.

**How I chose startups:** each candidate scores 0 or 1 on six criteria, and the total is stored as `fit_score`, which breaks ties in ranking:

1. Sector fit: AI agents and tooling, AI or ML infrastructure, dev tools, voice AI, career tech, fintech infra.
2. Stage: seed to Series B, small enough that a cold email reaches a founder.
3. Raised in the last 24 months (2025 or later).
4. Engineering-led, with a public tech footprint (open source, GitHub, eng blog).
5. Hiring signal: a careers page or open roles.
6. Team in Bangalore or Mumbai.

**The hand check changed a lot.** An initial list was drafted from public pages, then every row was re-checked against sources on 7 Dec 2026:

- **19 of 29 companies** had a wrong stage or year, mostly rounds that happened after the notes were taken. SigNoz and Plane never raised the Series A listed.
- **One startup was shutting down.** Rocket announced it will close on 31 Dec 2026, so I removed it and replaced it with Mem0.
- **Founder errors:** one co-founder could not be found in any source and was removed. Dashtoon's COO name was wrong (Gudipati, not Gannavarapu). CEO and COO roles were swapped at Plane, Fibr AI and Dashtoon. Four co-founders named in sources were added.
- **Many "Bangalore" startups are headquartered in San Francisco** with an India team, so `hq_city` now records only what a source confirms.
- **After rescoring, 9 companies fall below 4 of 6.** They stay in the sample for breadth and are the first to swap.

Full list: `data/VERIFICATION.md`. The lesson for a real product: **startup data goes stale within months**, so every row needs a `checked_on` date and a re-verification job (see section 9).

## 3. Email-finding method

`scripts/find_emails.py` runs in four steps and **never sends a message**: the SMTP conversation stops after `RCPT TO` and `QUIT`s.

1. **Pattern evidence first.** If any real address on the domain is public (`known_emails` column), the script learns its pattern (for example `f.last`) and tries that first.
2. **Candidates.** Eight patterns per founder, ordered by the prior for small Indian startups: `first@`, `first.last@`, `firstlast@`, `f.last@`, `flast@`, `first_last@`, `firstl@`, `last@`. Names are ASCII-folded (José → jose).
3. **DNS.** First a resolver check: if `gmail.com` has no MX, the network's DNS is broken, and the script refuses to write results rather than mark every founder invalid. It falls back to DNS-over-HTTPS when plain DNS is blocked. Then an MX lookup per domain, with the RFC 5321 implicit-MX rule (an A record with no MX still receives mail).
4. **SMTP.** One session per domain, throttled to one probe every 3 seconds:
   - A catch-all test with a random address. If the server accepts it, the domain accepts everything, so the result is `catch_all` and no per-person probes are sent.
   - Otherwise, `RCPT TO` for each candidate, stopping at the first 250.
   - All 5xx means `invalid`; 4xx or greylisting means `unknown`. Microsoft 365 answers are downgraded to `unknown`, because they are unreliable.

**Confidence:** an SMTP-verified address is high. Catch-all or unverified with public pattern evidence is medium. A guess without evidence is low.

**Testing without spamming anyone:** the probe logic is tested against a local fake SMTP server (`tests/test_find_emails.py`). The tests check that the evidence pattern is tried first, that a catch-all domain gets exactly one probe, that each domain gets one session, and that `DATA` is never sent.

**Results of the real run on 20 founders: [fill in]**

```bash
cd warmline
python scripts/find_emails.py --limit 20             # needs outbound port 25
python scripts/find_emails.py --limit 20 --no-smtp   # if port 25 is blocked
```

Then paste `data/email_results_summary.md` here: X verified, Y catch-all, Z unknown, plus the mail-provider split. Commit `data/email_results.csv`. Most home ISPs and cloud hosts block outbound port 25. If yours does, run from a small VPS that allows it, or report the MX and pattern results and state the limit. The build sandbox for this project blocked both DNS and port 25, which is why the resolver check above exists.

**Compliance:** only business-context emails that are public or derivable from a public pattern. Low volume, one personal email per founder, an opt-out line in every email ("reply no and I will not write again"), and removals honoured. Before running this at scale, I would check the plan against India's Digital Personal Data Protection Act 2023.

## 4. Matching and personalisation

**Score (0 to 100), computed in `app/matcher.py`:**

| Feature | Weight | How it is computed |
| --- | --- | --- |
| Skill to company fit | 30 | Cosine similarity between the user's skills, projects and interests and the company's one-liner, sector and tech tags, using MiniLM (`all-MiniLM-L6-v2`, CPU). Falls back to token overlap if the model is unavailable. Scaled from a similarity band to 0 to 30. |
| Shared college | 20 | Alias-normalised match ("Sardar Patel Institute of Technology" = "SPIT", "IITB" = "IIT Bombay") |
| Shared past company | 15 | Alias-normalised match on past employers; also fires if the user worked at the startup |
| Sector preference | 15 | Company sector is in the user's chosen sectors |
| Stage and hiring | 10 | 5 for seed to Series B, 5 for a live careers page |
| Location | 5 | City matches the preference, or the preference is Any or Remote |
| Email confidence | 5 | High 5, medium 3, low 0 |

Ties break on the company's `fit_score`. Rows with no reason chip are hidden, so every shown founder has at least one concrete reason. The hover breakdown shows points and evidence per feature.

**Reason chips** are templates filled from the feature that fired: "Both from SPIT", "Both worked at Postman", "You built a multi-agent RAG assistant; they build agent tooling", "Hiring, Series A, Bangalore".

**Grounded email (`app/writer.py`):**

1. **Facts sheet.** The sender's name and college, their two projects most similar to the company, their top three relevant skills, and the ask. The founder's first name, role and company, the product one-liner, and one recent public fact (the verified round). **Hooks:** the reason chips rewritten in the first person ("We both studied at SPIT"), strongest first.
2. **Prompt with hard rules:** use only the facts sheet, 120 words or fewer, three paragraphs (hook, who I am, one ask), no flattery adjectives, JSON output. The greeting and sign-off are added in code, so the model cannot drift there.
3. **Post-check.** Every capitalised token and number in the draft must appear in the facts sheet (sentence-initial common words excepted). If not, the model gets one retry with the offending words named. A second failure falls back to a template that is grounded by construction.
4. **The user stays in control.** The draft is editable, unsupported words are highlighted live as you type, and Regenerate is one click.

**Where the check fails:** it catches invented names and numbers ("Google I/O 2024", "300%"). It does not catch false claims made of lowercase common words, such as "I led the team". Paraphrased facts pass, which is the intent.

## 5. Tools and AI used

- **LLM:** any open model through Ollama (default `qwen2.5:7b-instruct`) for local runs, with JSON mode and a timeout. The same code can call any OpenAI-compatible endpoint (`LLM_PROVIDER=openai`). I used Groq's free tier with the open-weight `openai/gpt-oss-20b` to test the LLM path, at about 1 to 2 s per draft. On a free-tier rate limit (429), the client waits once, then the template takes over.
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` on CPU, precomputed per company at seed time.
- **PDF:** `pypdf`. **DNS:** `dnspython`. **SMTP:** standard-library `smtplib`.
- **Coding agents:** Claude Code (Anthropic) scaffolded and tested the app, ran the browser checks with Playwright, and did the source-by-source data verification with web search. **[fill in: any others you used, and for what]**

## 6. Tech stack and architecture

One FastAPI service with server-rendered pages, so there is one process and one deploy. Python owns everything that matters: PDF parsing, embeddings and SMTP probing.

```
Browser (Jinja + HTMX + Alpine, Tailwind built to static CSS)
   │
FastAPI app ── cv.py ────── pypdf → LLM JSON extraction, merged with regex + skills dictionary
   │        ── matcher.py ─ MiniLM similarity + alias matches → score, breakdown, reason chips
   │        ── writer.py ── facts sheet → LLM → post-check → retry → template
   │        ── sender.py ── Gmail SMTP (app password), SAFE_MODE recipient rewrite, .eml fallback
   │        ── llm.py ───── Ollama or OpenAI-compatible, JSON mode, timeout, returns None on failure
   │
SQLite (SQLModel)   ←  scripts/seed.py loads CSVs + embeddings
                    ←  scripts/find_emails.py writes data/email_results.csv, merged on seed
```

| Choice | Why |
| --- | --- |
| FastAPI + SQLModel | Typed models and fast to build; SQLite needs zero setup and moves to Postgres later |
| Jinja + HTMX + Alpine | Drawers, inline edits and live fact-checks without a separate frontend build or deploy |
| Vendored static assets | No CDN at runtime, works offline, and the Tailwind Play CDN is not meant for production |
| Every LLM call is optional | Rule-based CV extraction and template emails keep the demo working with no model at all |
| `SAFE_MODE` on by default | It is impossible to email a founder by accident during the assignment |

**Quality:** 35 tests (`make test`) cover the HTTP flow end to end, the grounding check, the ranking properties, SAFE_MODE, the SMTP probe against a fake server, and seed-data integrity.

**One bug worth noting:** newer SQLModel versions reject timezone-naive datetimes, which broke every database write until all timestamps became UTC-aware. The tests now cover this path.

## 7. Costs

**Demo: Rs 0.** Local Ollama, SQLite, Gmail SMTP from your own account, and the Groq free tier optionally for a hosted demo.

**Email finding per 1,000 founders** (estimate: about 700 domains, about 4 SMTP probes per founder before a hit, so about 4,700 probes):

| Item | Cost per 1,000 founders | Note |
| --- | --- | --- |
| Pattern generation, DNS, syntax | Rs 0 | Runs anywhere |
| SMTP probing from a small VPS that allows port 25 | About Rs 0 to 500 | You pay for the IP, not per check; one low-end VPS month covers many thousands of probes |
| Paid verifier for the uncertain 20 to 30% (catch-all, unknown) | About $8 | 200 to 300 checks fit in NeverBounce's smallest pack, $8 for 1,000 checks (pricing page, checked Nov 2026); ZeroBounce starts at $39 for 2,000 |
| Setup time | About 1 hour, then automated | |

**Total: roughly Rs 700 to 1,200 per 1,000 founders**, with Rs 85 to 90 per USD as a working rate. Paying a finder for all 1,000 costs more: Hunter's Starter plan alone is $49 a month, and a finder charges for every lookup, including the easy ones that free checks would have cleared. The hybrid route is cheaper because free DNS and SMTP checks clear most addresses before anything is paid for.

**Per user at scale:** a few LLM calls per user (CV extraction plus one draft per founder, about 1k tokens each), which costs close to nothing on an open model you host yourself. Shared, per-founder costs (verification and enrichment) are paid once and reused across users.

## 8. Limitations and trade-offs

- **Email results depend on port 25.** Where it is blocked, only DNS and pattern checks run. Catch-all and Microsoft 365 domains cannot be verified by SMTP at all.
- **Small, manually curated database.** It is accurate as of 7 Dec 2026 but goes stale quickly; this check found 19 outdated rounds in 29 companies. College and past-company fields exist only where a public source states them, so many founders have no college overlap to find.
- **The post-check is lexical.** It catches invented proper nouns and numbers, not false claims in lowercase prose.
- **Skill fit is coarse without embeddings.** The token-overlap fallback is weaker than MiniLM. The hosted demo may run without embeddings to fit a free tier.
- **No reply detection.** Status is updated by hand in the tracker.
- **Single user, no auth.** It is a demo, not a multi-tenant service.

## 9. Beyond the product

- **Warm-path finder:** rank alumni of your college or past company who already work at the startup, and draft an intro request to them instead of the founder. The alias maps and matcher already support this.
- **Proof-of-work link:** attach the one project link that best matches the startup's product, chosen by the same similarity score.
- **Follow-up sequence:** one polite follow-up after 4 days, built from a new public fact, stopped on reply. The tracker already stores follow-up dates.
- **Reply detection:** Gmail OAuth with IMAP or Gmail push, updating the tracker automatically.
- **Freshness job:** re-verify each company's round, team and careers page every 30 to 60 days, with `checked_on` driving the queue. This sample shows why that matters.
- **Community data flywheel:** Proofr users mark which founders replied, and that signal improves ranking for everyone. This ties into Proofr's hiring-community model.
- **Scale plan:** Postgres with pgvector, a job queue (RQ or Celery) for enrichment and verification, per-domain rate limits, and sending through each user's own mailbox for deliverability.
