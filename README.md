# proofr: Warmline

A cold-email tool for students and early engineers who want to work at Indian startups. Upload a CV and you get a ranked list of founders, each with a concrete reason to write to them. Then review a grounded email, send a test copy to yourself, and track the status.

The plan and PRD are in [Proofr Assignment Cold-Email Tool, Plan and PRD.md](Proofr%20Assignment%20Cold-Email%20Tool,%20Plan%20and%20PRD.md). The app is in [warmline/](warmline/).

> **Status: work in progress.** The full flow is built: onboarding, profile chips, ranking, drawer, compose, safe send, tracker and the email-finder CLI. It still needs an end-to-end test, a real email-finder run, and a hand check of the seed data.

## How it works

- **Explainable ranking.** A deterministic score from 0 to 100: skill fit using MiniLM embeddings (30), shared college (20), shared past company (15), sector (15), stage and hiring (10), location (5), email confidence (5). Every reason chip comes from a feature that fired on real data.
- **Grounded emails.** The LLM (Ollama) writes only from a facts sheet. A post-check flags any capitalised word or number that is not in the sheet. A draft that fails is retried once, and a second failure falls back to a template.
- **Safe send.** `SAFE_MODE=true` (the default) rewrites every recipient to your own address and adds a `[TEST]` prefix. Without SMTP credentials the email is saved as an `.eml` file in `data/outbox/`.
- **Email finder.** `scripts/find_emails.py` generates pattern candidates and runs an MX lookup, a catch-all test and an SMTP RCPT probe (it never sends mail). Results go to `data/email_results.csv`.
- **Frugal.** SQLite, a local open model and no paid APIs. Without an LLM, the app falls back to rule-based CV extraction and template emails.

## Run locally

```bash
cd warmline
pip install -r requirements.txt
cp .env.example .env          # fill in Gmail app password if you want real test sends
ollama pull qwen2.5:7b-instruct   # optional; any pulled model works via OLLAMA_MODEL
python scripts/seed.py
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. Or run `docker compose up` from `warmline/`.

Email finder:

```bash
python scripts/find_emails.py --limit 20            # needs outbound port 25
python scripts/find_emails.py --limit 20 --no-smtp  # MX and patterns only
python scripts/seed.py                              # load results into the app
```

## Data

`warmline/data/startups.csv` has 30 hand-curated startups and `people.csv` has 61 founders, each with a source URL. `yc_startups.csv` and `yc_people.csv` add 152 India-based YC startups and 279 founders, imported by `scripts/import_yc.py` from the open yc-oss dataset and public YC company pages and labelled `provenance=yc-import`. Total: 182 companies, 340 founders. Rows marked `verified=no` have not been checked by hand yet; stage, round and bio facts need confirming before use. No LinkedIn, Tracxn or Crunchbase scraping.

## Layout

```
warmline/
  app/        main.py (routes), models.py, cv.py, matcher.py, writer.py, sender.py, llm.py, embed.py, aliases.py, seeding.py, templates/
  scripts/    seed.py, find_emails.py
  data/       startups.csv, people.csv, email_results.csv (after a run)
```
