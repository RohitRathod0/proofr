"""Load data/startups.csv and data/people.csv into SQLite, overlay the email-finder
results, and precompute company embeddings. IDs come from the CSV so re-seeding
keeps outreach rows pointing at the same founders."""
import csv
import logging

from sqlmodel import Session, select

from app import embed
from app.config import DATA_DIR
from app.matcher import company_text
from app.models import Company, Person

log = logging.getLogger("warmline.seed")


def _list(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split("|") if x.strip()]


def _read(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


COMPANY_FILES = ["startups.csv", "yc_startups.csv"]  # hand-curated first, then the YC import
PEOPLE_FILES = ["people.csv", "yc_people.csv"]


def _read_all(names: list[str]) -> list[dict]:
    rows = []
    for n in names:
        if (DATA_DIR / n).exists():
            rows += _read(DATA_DIR / n)
    return rows


def load(session: Session, with_embeddings: bool = True) -> dict:
    companies = []
    for r in _read_all(COMPANY_FILES):
        crit = [int(x) for x in _list(r["criteria"])]
        companies.append(Company(
            id=int(r["id"]), name=r["name"], domain=r["domain"], website=r["website"], one_liner=r["one_liner"],
            sector=r["sector"], stage=r["stage"], last_round=r["last_round"], hq_city=r["hq_city"],
            founded_year=int(float(r["founded_year"])) if r["founded_year"] else None, team_size_band=r["team_size_band"],
            tech_tags=_list(r["tech_tags"]), hiring_url=r["hiring_url"], criteria=crit, fit_score=sum(crit),
            why_me=r["why_me"], known_emails=r.get("known_emails", ""), source_urls=_list(r["source_urls"]),
            verified=r.get("verified", "").lower() == "yes", provenance=r.get("provenance") or "curated",
        ))
    if with_embeddings and embed.enabled():
        vecs = embed.embed([company_text(c) for c in companies])
        for c, v in zip(companies, vecs or []):
            c.embedding = v

    results = {}
    res_path = DATA_DIR / "email_results.csv"
    if res_path.exists():
        for r in _read(res_path):
            results[int(r["person_id"])] = r

    people = []
    for r in _read_all(PEOPLE_FILES):
        p = Person(
            id=int(r["id"]), company_id=int(r["company_id"]), name=r["name"], role=r["role"], bio=r["bio"],
            education=_list(r["education"]), past_companies=_list(r["past_companies"]), city=r["city"],
            public_profile_url=r["public_profile_url"], email=r["email"], email_status=r["email_status"] or "unknown",
            email_confidence=r["email_confidence"], email_method=r["email_method"], source_urls=_list(r["source_urls"]),
            verified=r.get("verified", "").lower() == "yes", provenance=r.get("provenance") or "curated",
        )
        found = results.get(p.id)
        if found and not p.email and found.get("best_email"):
            p.email = found["best_email"]
            p.email_status = found["status"]
            p.email_confidence = found["confidence"]
            p.email_method = found["method"]
        people.append(p)

    for c in companies:
        session.merge(c)
    session.commit()
    for p in people:
        session.merge(p)
    session.commit()
    return {"companies": len(companies), "people": len(people), "email_results": len(results),
            "embeddings": bool(companies and companies[0].embedding)}


def ensure_seeded(session: Session) -> None:
    if session.exec(select(Company)).first() is None:
        log.info("Empty database, seeding from CSV: %s", load(session))
