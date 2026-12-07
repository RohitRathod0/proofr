"""Ranking is deterministic, explainable and alias-aware."""
from app import matcher
from app.aliases import normalize_college, normalize_company
from app.models import Company, Person


def _company(**kw):
    base = dict(id=1, name="Acme", one_liner="Platform for AI agents and tool calling", sector="AI agents and tooling",
                stage="Series A", hq_city="Bangalore", tech_tags=["python", "llm", "agents"], hiring_url="https://x/careers",
                fit_score=6)
    base.update(kw)
    return Company(**base)


def test_aliases():
    assert normalize_college("Sardar Patel Institute of Technology, Mumbai") == "SPIT"
    assert normalize_college("IITB") == "IIT Bombay"
    assert normalize_college("Indian Institute of Technology Bombay") == "IIT Bombay"
    assert normalize_company("Facebook") == "Meta"


def test_shared_college_fires_through_alias(demo_profile):
    person = Person(id=1, company_id=1, name="X Y", education=["SPIT"], email_confidence="high")
    res = matcher.score_person(demo_profile, person, _company(), matcher.user_text(demo_profile))
    assert res["breakdown"]["college"]["points"] == 20
    assert res["reasons"][0] == "Both from SPIT"
    assert res["breakdown"]["email"]["points"] == 5


def test_shared_company_fires(demo_profile):
    person = Person(id=1, company_id=1, name="X Y", past_companies=["Postman"])
    res = matcher.score_person(demo_profile, person, _company(), matcher.user_text(demo_profile))
    assert res["breakdown"]["company"]["points"] == 15
    assert "Both worked at Postman" in res["reasons"]


def test_no_overlap_scores_lower_and_breakdown_sums(demo_profile):
    strong = Person(id=1, company_id=1, name="A", education=["SPIT"], past_companies=["Postman"])
    weak = Person(id=2, company_id=2, name="B")
    c_weak = _company(id=2, sector="Fintech infra", stage="Series D", hq_city="Delhi", hiring_url="",
                      one_liner="Payments ledger", tech_tags=["java"])
    ut = matcher.user_text(demo_profile)
    s1 = matcher.score_person(demo_profile, strong, _company(), ut)
    s2 = matcher.score_person(demo_profile, weak, c_weak, ut)
    assert s1["score"] > s2["score"]
    for s in (s1, s2):
        assert abs(s["score"] - sum(v["points"] for v in s["breakdown"].values())) < 0.01
        assert 0 <= s["score"] <= 100
        assert sum(v["max"] for v in s["breakdown"].values()) == 100


def test_score_is_deterministic(demo_profile):
    person = Person(id=1, company_id=1, name="A", education=["SPIT"])
    ut = matcher.user_text(demo_profile)
    assert matcher.score_person(demo_profile, person, _company(), ut) == matcher.score_person(
        demo_profile, person, _company(), ut)


def test_rank_on_seed_data_every_row_has_a_reason(client, demo_profile):
    from sqlmodel import Session

    from app.models import engine

    with Session(engine) as s:
        rows = matcher.rank(s, demo_profile, persist=False)
    assert 0 < len(rows) <= 20
    assert all(r["reasons"] for r in rows)
    scores = [r["score"] for r in rows]
    assert scores == sorted(scores, reverse=True)
