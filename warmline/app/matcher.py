"""Deterministic, explainable ranking. Every point and every reason chip comes from a
feature that fired on real data; the LLM is never asked who matches.

    python -m app.matcher          # prints top matches for the latest profile
"""
import re
from typing import Optional

from sqlmodel import Session, delete, select

from app import embed
from app.aliases import STAGES, normalize_college, normalize_company
from app.models import Company, Match, Person, Profile

WEIGHTS = {
    "skill_fit": 30,
    "college": 20,
    "company": 15,
    "sector": 15,
    "stage_hiring": 10,
    "location": 5,
    "email": 5,
}
LABELS = {
    "skill_fit": "Skill to company fit",
    "college": "Shared college",
    "company": "Shared past company",
    "sector": "Sector preference",
    "stage_hiring": "Stage and hiring",
    "location": "Location fit",
    "email": "Email confidence",
}


def company_text(c: Company) -> str:
    return f"{c.name}: {c.one_liner}. Sector: {c.sector}. Tech: {', '.join(c.tech_tags)}"


def user_text(p: Profile) -> str:
    parts = p.skills + p.projects + p.interests + ([p.target_role] if p.target_role else [])
    return "; ".join(parts)


def _scale(sim: float) -> float:
    lo, hi = (0.25, 0.70) if embed.enabled() else (0.0, 0.35)
    return max(0.0, min(1.0, (sim - lo) / (hi - lo)))


def _short(one_liner: str, words: int = 9) -> str:
    w = one_liner.split()
    s = " ".join(w[:words]) + ("…" if len(w) > words else "")
    return s[0].lower() + s[1:] if s and not s[:2].isupper() else s


def _skill_overlap(p: Profile, c: Company) -> tuple[list[str], Optional[str]]:
    """Skills that literally appear in the company's tags or one-liner, and the
    user project most similar to the company (if any is close enough)."""
    hay = " " + " ".join(c.tech_tags).lower() + " " + c.one_liner.lower() + " "
    direct = []
    for s in p.skills:
        sl = s.lower().strip()
        if len(sl) > 1 and re.search(rf"(?<![a-z0-9]){re.escape(sl)}(?![a-z0-9])", hay):
            direct.append(s)
    best_proj, best_sim = None, 0.0
    ctext = company_text(c)
    for proj in p.projects:
        sim = embed.similarity(proj, ctext, vec_b=tuple(c.embedding) if c.embedding and embed.enabled() else None)
        if sim > best_sim:
            best_proj, best_sim = proj, sim
    threshold = 0.25 if embed.enabled() else 0.15
    return direct, (best_proj if best_sim >= threshold else None)


def score_person(p: Profile, person: Person, c: Company, utext: str) -> dict:
    bd: dict[str, dict] = {}
    reasons: list[str] = []

    # 1. Skill to company fit (semantic)
    vec = tuple(c.embedding) if c.embedding and embed.enabled() else None
    sim = embed.similarity(utext, company_text(c), vec_b=vec) if utext else 0.0
    pts = round(WEIGHTS["skill_fit"] * _scale(sim), 1)
    direct, proj = _skill_overlap(p, c)
    detail = f"similarity {sim:.2f}"
    if direct:
        detail += f"; shared: {', '.join(direct[:4])}"
    bd["skill_fit"] = {"points": pts, "max": WEIGHTS["skill_fit"], "detail": detail}
    if proj and pts >= 8:
        reasons.append(f"You built {_short(proj, 7)}; they build {_short(c.one_liner)}")
    elif direct and pts >= 6:
        reasons.append(f"You work with {', '.join(direct[:2])}; {c.name} builds on it")

    # 2. Shared college
    mine = {normalize_college(e): e for e in p.education if e.strip()}
    theirs = {normalize_college(e) for e in person.education if e.strip()}
    shared = [k for k in mine if k in theirs]
    bd["college"] = {"points": WEIGHTS["college"] if shared else 0, "max": WEIGHTS["college"],
                     "detail": f"both: {shared[0]}" if shared else "no overlap"}
    if shared:
        reasons.insert(0, f"Both from {shared[0]}")

    # 3. Shared past company (person's past companies, or the user worked at this startup)
    mine_c = {normalize_company(x) for x in p.companies if x.strip()}
    theirs_c = {normalize_company(x): x for x in person.past_companies if x.strip()}
    theirs_c.setdefault(normalize_company(c.name), c.name)
    shared_c = [theirs_c[k] for k in theirs_c if k in mine_c]
    bd["company"] = {"points": WEIGHTS["company"] if shared_c else 0, "max": WEIGHTS["company"],
                     "detail": f"both: {shared_c[0]}" if shared_c else "no overlap"}
    if shared_c:
        reasons.insert(1 if shared else 0, f"Both worked at {shared_c[0]}")

    # 4. Sector preference
    in_sector = c.sector in (p.sectors or [])
    bd["sector"] = {"points": WEIGHTS["sector"] if in_sector else 0, "max": WEIGHTS["sector"],
                    "detail": c.sector + (" (on your list)" if in_sector else " (not selected)")}
    if in_sector and len(reasons) < 2:
        reasons.append(f"{c.sector} is on your list")

    # 5. Stage and hiring signal
    stage_ok = c.stage in STAGES
    hiring = bool(c.hiring_url)
    bd["stage_hiring"] = {"points": (5 if stage_ok else 0) + (5 if hiring else 0), "max": WEIGHTS["stage_hiring"],
                          "detail": f"{c.stage or 'stage unknown'}; {'careers page live' if hiring else 'no careers page found'}"}

    # 6. Location fit
    pref = (p.location_pref or "Any").strip()
    loc_ok = pref.lower() in {"any", "remote", ""} or pref.lower() in c.hq_city.lower()
    bd["location"] = {"points": WEIGHTS["location"] if loc_ok else 0, "max": WEIGHTS["location"],
                      "detail": f"{c.hq_city} vs preference {pref}"}

    if hiring and stage_ok:
        bits = ["Hiring", c.stage] + ([c.hq_city] if loc_ok else [])
        reasons.append(", ".join(bits))

    # 7. Email confidence
    ep = {"high": 5, "medium": 3}.get(person.email_confidence, 0)
    bd["email"] = {"points": ep, "max": WEIGHTS["email"],
                   "detail": f"{person.email_status}" + (f" ({person.email_confidence})" if person.email_confidence else "")}

    total = round(sum(v["points"] for v in bd.values()), 1)
    return {"score": min(100.0, total), "breakdown": bd, "reasons": reasons[:3]}


def rank(session: Session, profile: Profile, sector: str = "", stage: str = "", city: str = "",
         limit: int = 20, persist: bool = True) -> list[dict]:
    companies = {c.id: c for c in session.exec(select(Company)).all()}
    people = session.exec(select(Person)).all()
    utext = user_text(profile)
    rows = []
    for person in people:
        c = companies.get(person.company_id)
        if not c:
            continue
        if sector and c.sector != sector:
            continue
        if stage and c.stage != stage:
            continue
        if city and city.lower() not in c.hq_city.lower():
            continue
        res = score_person(profile, person, c, utext)
        if not res["reasons"]:
            continue  # every shown row must carry at least one real reason
        rows.append({"person": person, "company": c, **res})
    rows.sort(key=lambda r: (-r["score"], -r["company"].fit_score, r["person"].id))
    rows = rows[:limit]
    if persist and profile.id:
        session.exec(delete(Match).where(Match.profile_id == profile.id))
        for r in rows:
            session.add(Match(profile_id=profile.id, person_id=r["person"].id, score=r["score"],
                              breakdown_json=r["breakdown"], reasons=r["reasons"]))
        session.commit()
    return rows


if __name__ == "__main__":
    from app.models import engine

    with Session(engine) as s:
        prof = s.exec(select(Profile).order_by(Profile.id.desc())).first()
        if not prof:
            prof = Profile(name="Demo", education=["SPIT"], skills=["python", "llm", "agents", "rag", "fastapi"],
                           projects=["multi-agent RAG assistant for support tickets"], sectors=["AI agents and tooling"],
                           location_pref="Any")
        for r in rank(s, prof, persist=False):
            print(f"{r['score']:5.1f}  {r['person'].name:28s} {r['company'].name:14s} {' | '.join(r['reasons'])}")
