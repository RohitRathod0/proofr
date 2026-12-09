"""SQLModel tables. List fields are JSON columns; always assign a new list to mutate."""
from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import JSON, Column, Field, Session, SQLModel, create_engine

from app.config import DATABASE_URL


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _list_col():
    return Field(default_factory=list, sa_column=Column(JSON))


class Profile(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    email: str = ""
    education: list = _list_col()
    companies: list = _list_col()
    skills: list = _list_col()
    projects: list = _list_col()
    interests: list = _list_col()
    target_role: str = ""
    sectors: list = _list_col()
    location_pref: str = ""
    ask: str = "internship"
    cv_text: str = ""
    extraction_method: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Company(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    domain: str = ""
    website: str = ""
    one_liner: str = ""
    sector: str = ""
    stage: str = ""
    last_round: str = ""
    hq_city: str = ""
    founded_year: Optional[int] = None
    team_size_band: str = ""
    tech_tags: list = _list_col()
    hiring_url: str = ""
    criteria: list = _list_col()
    fit_score: int = 0
    why_me: str = ""
    known_emails: str = ""
    source_urls: list = _list_col()
    verified: bool = False
    provenance: str = "curated"  # curated (hand-picked) | yc-import (open YC data, not hand-checked)
    embedding: list = _list_col()


class Person(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="company.id", index=True)
    name: str
    role: str = ""
    bio: str = ""
    education: list = _list_col()
    past_companies: list = _list_col()
    city: str = ""
    public_profile_url: str = ""
    email: str = ""
    email_status: str = "unknown"  # verified | catch_all | unverified | invalid | unknown
    email_confidence: str = ""  # high | medium | low
    email_method: str = ""
    source_urls: list = _list_col()
    verified: bool = False
    provenance: str = "curated"


class Match(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: int = Field(index=True)
    person_id: int = Field(index=True)
    score: float = 0
    breakdown_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    reasons: list = _list_col()


OUTREACH_STATUSES = ["Drafted", "Sent", "Replied", "Meeting", "Rejected", "No reply"]


class Outreach(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    profile_id: int = Field(index=True)
    person_id: int = Field(index=True)
    subject: str = ""
    body: str = ""
    facts_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    flags: list = _list_col()
    method: str = ""  # llm | template | edited
    status: str = "Drafted"
    sent_to: str = ""
    sent_at: Optional[datetime] = None
    follow_up_on: Optional[date] = None
    notes: str = ""
    history: list = _list_col()  # [{status, at}]
    updated_at: datetime = Field(default_factory=utcnow)


connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    """Tiny migration: add columns that exist on the models but not yet in SQLite."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    ddl = col.type.compile(dialect=engine.dialect)
                    default = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                    dflt = f" DEFAULT '{default}'" if isinstance(default, str) else (f" DEFAULT {int(default)}" if isinstance(default, (bool, int)) else "")
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl}{dflt}'))


def get_session():
    with Session(engine) as session:
        yield session
