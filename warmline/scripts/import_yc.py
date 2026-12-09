"""Import India-based YC startups and their founders from open, public sources.

Companies: the open yc-oss dataset (https://github.com/yc-oss/api), a JSON mirror of
YC's public directory. Founders: each company's public YC page
(ycombinator.com/companies/<slug>, allowed by YC's robots.txt), fetched once, one
request every few seconds, cached in data/raw/. Nothing from LinkedIn is scraped;
a founder's LinkedIn URL is kept only as the link YC itself shows.

    python scripts/import_yc.py                 # fetch + write data/yc_startups.csv, data/yc_people.csv
    python scripts/import_yc.py --max-team 300 --delay 3
    python scripts/import_yc.py --offline       # rebuild CSVs from the cache only

Every row is marked provenance=yc-import and verified=no.
"""
import argparse
import csv
import html
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.aliases import find_colleges_in, find_companies_in, normalize_city  # noqa: E402

DATA = ROOT / "data"
RAW = DATA / "raw" / "yc"
DATASET_URL = "https://yc-oss.github.io/api/companies/all.json"
UA = "warmline-importer/0.1 (research; low volume; contact via repo)"

# First rule that matches wins. Keywords are matched as whole words against
# industries + tags + one-liner.
SECTOR_RULES = [
    ("AI agents and tooling", ["ai agent", "ai agents", "agentic", "agents", "ai assistant", "copilot"]),
    ("Voice AI", ["voice", "speech", "conversational ai"]),
    ("AI infrastructure", ["llm", "llms", "mlops", "inference", "gpu", "machine learning infrastructure", "foundation model"]),
    ("Dev tools", ["developer tools", "devops", "devsecops", "open source", "api", "apis", "infrastructure", "testing", "observability", "databases"]),
    ("Fintech infra", ["fintech", "payments", "banking", "lending", "insurance", "finance", "credit", "neobank"]),
    ("Career and hiring tech", ["recruiting", "hiring", "hr tech", "human resources", "jobs", "talent", "edtech", "education"]),
    ("Security and compliance SaaS", ["security", "cybersecurity", "compliance"]),
    ("Healthcare", ["healthcare", "health", "medical", "healthtech", "diagnostics"]),
    ("Consumer AI", ["generative ai", "artificial intelligence", "ai", "machine learning"]),
    ("B2B SaaS", ["b2b", "saas", "enterprise", "productivity", "analytics", "supply chain", "logistics"]),
    ("Consumer", ["consumer", "ecommerce", "e-commerce", "marketplace", "social", "gaming", "media"]),
]
TARGET_SECTORS = {"AI agents and tooling", "AI infrastructure", "AI dev tools", "Voice AI", "Dev tools",
                  "Career and hiring tech", "Fintech infra"}

COMPANY_FIELDS = ["id", "name", "domain", "website", "one_liner", "sector", "stage", "last_round", "hq_city",
                  "founded_year", "team_size_band", "tech_tags", "hiring_url", "criteria", "why_me", "known_emails",
                  "source_urls", "verified", "provenance"]
PEOPLE_FIELDS = ["id", "company_id", "name", "role", "bio", "education", "past_companies", "city",
                 "public_profile_url", "email", "email_status", "email_confidence", "email_method", "source_urls",
                 "verified", "provenance"]


def sector_for(c: dict) -> str:
    hay = " " + " ".join([*(c.get("industries") or []), *(c.get("tags") or []), c.get("one_liner") or ""]).lower() + " "
    hay = re.sub(r"[^a-z0-9+ -]", " ", hay)
    for sector, kws in SECTOR_RULES:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", hay) for k in kws):
            return sector
    return "Other"


def band(n) -> str:
    if not n:
        return ""
    for hi, label in [(10, "1-10"), (50, "11-50"), (200, "51-200"), (500, "201-500")]:
        if n <= hi:
            return label
    return "500+"


def domain_of(url: str) -> str:
    m = re.match(r"https?://(?:www\.)?([^/:?#]+)", url or "")
    return m.group(1).lower() if m else ""


def clean_text(s) -> str:
    s = "" if s in (None, "None") else str(s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_page(client: httpx.Client, slug: str, delay: float, offline: bool) -> dict | None:
    """Returns the company JSON embedded in the YC page (data-page attribute), cached."""
    cache = RAW / f"{slug}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    if offline:
        return None
    time.sleep(delay)
    try:
        r = client.get(f"https://www.ycombinator.com/companies/{slug}")
        if r.status_code != 200:
            print(f"  ! {slug}: HTTP {r.status_code}")
            return None
        m = re.search(r'data-page="([^"]+)"', r.text)
        if not m:
            print(f"  ! {slug}: no data-page payload")
            return None
        company = json.loads(html.unescape(m.group(1))).get("props", {}).get("company", {})
        keep = {k: company.get(k) for k in ["slug", "name", "city", "location", "year_founded", "github_url", "founders"]}
        keep["founders"] = [{k: f.get(k) for k in ["full_name", "title", "founder_bio", "linkedin_url", "is_active"]}
                            for f in (company.get("founders") or [])]
        cache.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")
        return keep
    except (httpx.HTTPError, json.JSONDecodeError) as e:
        print(f"  ! {slug}: {e}")
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-team", type=int, default=300, help="skip companies larger than this")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between YC page requests")
    ap.add_argument("--limit", type=int, default=0, help="only the first N companies (for testing)")
    ap.add_argument("--offline", action="store_true", help="use cached pages only")
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    ds_cache = RAW.parent / "yc_all.json"
    if not ds_cache.exists() and not args.offline:
        print(f"Downloading {DATASET_URL}")
        ds_cache.write_bytes(httpx.get(DATASET_URL, timeout=120, headers={"User-Agent": UA}).content)
    dataset = json.loads(ds_cache.read_text(encoding="utf-8"))

    curated_domains = {r["domain"] for r in csv.DictReader(open(DATA / "startups.csv", encoding="utf-8"))}
    picked = [
        c for c in dataset
        if c.get("status") == "Active" and not c.get("nonprofit")
        and ("India" in (c.get("all_locations") or "") or "India" in (c.get("regions") or []))
        and (c.get("team_size") or 0) <= args.max_team and domain_of(c.get("website")) not in curated_domains
    ]
    picked.sort(key=lambda c: c["slug"])
    if args.limit:
        picked = picked[: args.limit]
    print(f"{len(picked)} active India YC companies with team <= {args.max_team} (curated ones skipped)")

    two_years_ago = (datetime.now(timezone.utc) - timedelta(days=730)).timestamp()
    companies, people = [], []
    with httpx.Client(timeout=30, headers={"User-Agent": UA}, follow_redirects=True) as client:
        for i, c in enumerate(picked, 1):
            page = fetch_page(client, c["slug"], args.delay, args.offline)
            print(f"[{i}/{len(picked)}] {c['name']}: {len(page['founders']) if page else 'no page'} founders")
            cid = 100000 + int(c["id"])
            sector = sector_for(c)
            city = normalize_city((page or {}).get("city") or (c.get("all_locations") or "").split(";")[0])
            stage = "Early (YC)" if c.get("stage") == "Early" else f"{c.get('stage') or 'Unknown'} (YC)"
            criteria = [
                int(sector in TARGET_SECTORS),
                int(stage == "Early (YC)"),
                int((c.get("launched_at") or 0) >= two_years_ago),
                int(bool((page or {}).get("github_url"))),
                int(bool(c.get("isHiring"))),
                int(city in {"Bangalore", "Mumbai"} or "remote" in (c.get("all_locations") or "").lower()),
            ]
            tags = sorted({t.lower() for t in (c.get("tags") or []) + (c.get("industries") or [])})
            companies.append({
                "id": cid, "name": c["name"], "domain": domain_of(c.get("website")), "website": c.get("website") or "",
                "one_liner": clean_text(c.get("one_liner")), "sector": sector, "stage": stage,
                "last_round": f"YC {c.get('batch') or ''}".strip(), "hq_city": city,
                "founded_year": (page or {}).get("year_founded") or "", "team_size_band": band(c.get("team_size")),
                "tech_tags": "|".join(tags), "hiring_url": f"{c['url']}/jobs" if c.get("isHiring") else "",
                "criteria": "|".join(map(str, criteria)), "why_me": "", "known_emails": "",
                "source_urls": "|".join(u for u in [c.get("url"), c.get("website")] if u),
                "verified": "no", "provenance": "yc-import",
            })
            for j, f in enumerate((page or {}).get("founders") or []):
                if str(f.get("is_active")) == "False" or not clean_text(f.get("full_name")):
                    continue
                bio = clean_text(f.get("founder_bio"))[:500]
                people.append({
                    "id": cid * 10 + j, "company_id": cid, "name": clean_text(f["full_name"]),
                    "role": clean_text(f.get("title")) or "Founder", "bio": bio,
                    "education": "|".join(find_colleges_in(bio)), "past_companies": "|".join(find_companies_in(bio)),
                    "city": city, "public_profile_url": clean_text(f.get("linkedin_url")),
                    "email": "", "email_status": "unknown", "email_confidence": "", "email_method": "",
                    "source_urls": c.get("url") or "", "verified": "no", "provenance": "yc-import",
                })

    for path, fields, rows in [(DATA / "yc_startups.csv", COMPANY_FIELDS, companies),
                               (DATA / "yc_people.csv", PEOPLE_FIELDS, people)]:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    with_edu = sum(1 for p in people if p["education"])
    print(f"\nWrote {len(companies)} companies to data/yc_startups.csv and {len(people)} founders to data/yc_people.csv")
    print(f"Founders with a recognised college in their YC bio: {with_edu}")
    print("Run `python scripts/seed.py` to load them.")


if __name__ == "__main__":
    main()
