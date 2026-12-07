"""Seed data integrity: the brief's minimums, a source on every row, and referential checks."""
import csv
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def _read(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_minimum_sample_and_sources():
    companies, people = _read("startups.csv"), _read("people.csv")
    assert len(companies) >= 30
    assert len(people) >= 40
    assert all(r["source_urls"].startswith("http") for r in companies + people)
    assert len({r["id"] for r in companies}) == len(companies)
    assert len({r["id"] for r in people}) == len(people)


def test_people_point_at_real_companies_and_every_company_has_a_founder():
    cids = {r["id"] for r in _read("startups.csv")}
    people = _read("people.csv")
    assert all(p["company_id"] in cids for p in people)
    assert cids == {p["company_id"] for p in people}


def test_criteria_are_six_binary_flags():
    for r in _read("startups.csv"):
        flags = r["criteria"].split("|")
        assert len(flags) == 6 and set(flags) <= {"0", "1"}, r["name"]


def test_shut_down_and_unsourced_rows_are_gone():
    names = {r["name"] for r in _read("startups.csv")}
    assert "Rocket" not in names
    assert "Sawan Gupta" not in {p["name"] for p in _read("people.csv")}


def test_reseed_removes_rows_dropped_from_csv(client):
    from sqlmodel import Session, select

    from app.models import Company, Person, engine
    from app.seeding import load

    with Session(engine) as s:
        s.add(Company(id=999, name="Gone Inc"))
        s.commit()
        s.add(Person(id=999, company_id=999, name="Gone Founder"))
        s.commit()
        load(s, with_embeddings=False)
        assert s.get(Person, 999) is None and s.get(Company, 999) is None
        assert len(s.exec(select(Company)).all()) == len(_read("startups.csv"))
