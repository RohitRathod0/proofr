# proofr: Warmline

A cold-email tool for students and early engineers who want to work at Indian startups. Upload a CV and you get a ranked list of founders, each with a concrete reason to write to them. Then review a short email written only from verified facts, send a test copy to yourself, and track replies.

- Plan and PRD: [Proofr Assignment Cold-Email Tool, Plan and PRD.md](Proofr%20Assignment%20Cold-Email%20Tool,%20Plan%20and%20PRD.md)
- Methodology (the 9 sections of the brief): [warmline/docs/METHODOLOGY.md](warmline/docs/METHODOLOGY.md)
- Data audit: [warmline/data/VERIFICATION.md](warmline/data/VERIFICATION.md)
- App: [warmline/](warmline/)

| Matches, with the score breakdown | Grounded email and facts sheet |
| --- | --- |
| ![Matches](warmline/docs/screenshots/3-matches.png) | ![Compose](warmline/docs/screenshots/5-compose.png) |
| **Founder drawer** | **Unsupported words flagged live** |
| ![Drawer](warmline/docs/screenshots/4-drawer.png) | ![Flagged](warmline/docs/screenshots/6-flagged.png) |

## How it works

- **Explainable ranking.** A deterministic score from 0 to 100: skill fit using MiniLM embeddings (30), shared college (20), shared past company (15), sector (15), stage and hiring (10), location (5), email confidence (5). Every reason chip comes from a feature that fired on real data, and you can hover a score to see the breakdown.
- **Grounded emails.** The LLM writes only from a facts sheet. A post-check flags any capitalised word or number that is not in the sheet. A failing draft is retried once, and a second failure falls back to a template that is grounded by construction. Flags update live as you edit.
- **Safe send.** `SAFE_MODE=true` (the default) rewrites every recipient to your own address and adds `[TEST]`. Without SMTP credentials, the email is saved as an `.eml` file in `data/outbox/`.
- **Email finder.** `scripts/find_emails.py` tries the pattern from any public address first, then pattern candidates, MX, a catch-all test and an SMTP RCPT probe. It never sends mail, and it refuses to write results if DNS is broken.
- **Frugal.** SQLite, a local open model, and no paid APIs. With no LLM at all, the app falls back to rule-based CV extraction and template emails.
- **Verified data.** 30 startups and 64 founders, each checked against public sources on 7 Dec 2026, with source URLs and change notes per row.

## Run locally

```bash
cd warmline
pip install -r requirements.txt
cp .env.example .env              # optional: Gmail app password for real test sends
ollama pull qwen2.5:7b-instruct   # optional: without a model the app uses templates
python scripts/seed.py
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. Or run everything with Docker, which also pulls the model:

```bash
cd warmline && docker compose up
```

No GPU or Ollama? Use any OpenAI-compatible endpoint serving an open model, for example Groq's free tier. Set `LLM_PROVIDER=openai`, `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`.

Tests (35, including the full HTTP flow and an SMTP probe against a fake server):

```bash
cd warmline && make test
```

Email finder (needs outbound port 25, which most home ISPs and cloud hosts block):

```bash
python scripts/find_emails.py --limit 20             # full run
python scripts/find_emails.py --limit 20 --no-smtp   # MX and patterns only
python scripts/seed.py                               # load results into the app
```

## Layout

```
warmline/
  app/        main.py (routes), models.py, cv.py, matcher.py, writer.py, sender.py, llm.py, embed.py,
              aliases.py, seeding.py, templates/, static/ (built CSS, vendored htmx and Alpine)
  scripts/    seed.py, find_emails.py
  data/       startups.csv, people.csv, VERIFICATION.md, email_results.csv (after a run)
  tests/      pytest suite and a sample CV
  docs/       METHODOLOGY.md, screenshots/
  frontend/   Tailwind config; `make css` rebuilds app/static/app.css
```

## Status

Built and tested: onboarding, profile chips, ranking, drawer, compose with live fact-checking, safe send, tracker, and the email-finder CLI. The data has been checked by hand.

Still to do on a machine with outbound port 25: the real email-finder run on 20 founders. Commit `data/email_results.csv` and add the summary to section 3 of the methodology.
