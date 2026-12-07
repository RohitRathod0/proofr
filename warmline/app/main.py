"""Warmline: CV in, ranked founders out, grounded email, safe test send, tracker."""
import json
import logging
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app import config, cv, embed, llm, matcher, sender, writer
from app.aliases import CITIES, SECTORS, STAGES
from app.models import (OUTREACH_STATUSES, Company, Match, Outreach, Person, Profile, engine, get_session, init_db,
                        utcnow)
from app.seeding import ensure_seeded

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with Session(engine) as s:
        ensure_seeded(s)
    yield


app = FastAPI(title="Warmline", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.globals.update(SAFE_MODE=config.SAFE_MODE, STATUSES=OUTREACH_STATUSES)
IST = timezone(timedelta(hours=5, minutes=30))  # India has no DST, so a fixed offset is exact


def to_ist(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(IST)


templates.env.filters["ist"] = to_ist


def current_profile(session: Session) -> Optional[Profile]:
    return session.exec(select(Profile).order_by(Profile.id.desc())).first()


def require_profile(session: Session) -> Profile:
    p = current_profile(session)
    if not p:
        raise HTTPException(status_code=303, headers={"Location": "/"})
    return p


def _json_list(raw: str) -> list[str]:
    try:
        v = json.loads(raw or "[]")
    except json.JSONDecodeError:
        v = [x for x in (raw or "").split(",")]
    out, seen = [], set()
    for x in v if isinstance(v, list) else []:
        x = str(x).strip()
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out


# ---------- onboarding and profile ----------

@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: Session = Depends(get_session)):
    return templates.TemplateResponse(request, "index.html", {
        "profile": current_profile(session), "sectors": SECTORS, "cities": CITIES,
        "llm_ok": llm.available(), "model": config.LLM_MODEL,
    })


@app.post("/onboard")
async def onboard(
    request: Request,
    cv_file: UploadFile = File(None),
    cv_text: str = Form(""),
    target_role: str = Form(""),
    sectors: list[str] = Form([]),
    location_pref: str = Form("Any"),
    ask: str = Form("internship"),
    session: Session = Depends(get_session),
):
    text = cv_text.strip()
    if cv_file is not None and cv_file.filename:
        data = await cv_file.read()
        if len(data) > config.MAX_CV_BYTES:
            raise HTTPException(413, "CV is larger than 5 MB")
        try:
            text = cv.extract_text(data) or text
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, f"Could not read that PDF: {e}") from e
    if not text:
        raise HTTPException(400, "Upload a PDF CV or paste its text.")
    prof, method = cv.extract_profile(text)
    p = Profile(
        name=prof["name"], email=prof["email"], education=prof["education"], companies=prof["companies"],
        skills=prof["skills"], projects=prof["projects"], interests=prof["interests"], target_role=target_role,
        sectors=sectors, location_pref=location_pref, ask=ask, cv_text=text, extraction_method=method,
    )
    session.add(p)
    session.commit()
    return RedirectResponse("/profile", status_code=303)


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, session: Session = Depends(get_session)):
    p = current_profile(session)
    if not p:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(request, "profile.html", {"p": p, "sectors": SECTORS, "cities": CITIES})


@app.post("/profile")
def profile_save(
    name: str = Form(""), email: str = Form(""), target_role: str = Form(""), location_pref: str = Form("Any"),
    ask: str = Form("internship"), sectors: list[str] = Form([]),
    education: str = Form("[]"), companies: str = Form("[]"), skills: str = Form("[]"),
    projects: str = Form("[]"), interests: str = Form("[]"),
    session: Session = Depends(get_session),
):
    p = require_profile(session)
    p.name, p.email, p.target_role, p.location_pref, p.ask = name.strip(), email.strip(), target_role, location_pref, ask
    p.sectors = list(sectors)
    p.education, p.companies = _json_list(education), _json_list(companies)
    p.skills, p.projects, p.interests = _json_list(skills), _json_list(projects), _json_list(interests)
    p.updated_at = utcnow()
    session.add(p)
    session.commit()
    return RedirectResponse("/matches", status_code=303)


# ---------- matches and people ----------

@app.get("/matches", response_class=HTMLResponse)
def matches_page(request: Request, sector: str = "", stage: str = "", city: str = "",
                 session: Session = Depends(get_session)):
    p = current_profile(session)
    if not p:
        return RedirectResponse("/", status_code=303)
    rows = matcher.rank(session, p, sector=sector, stage=stage, city=city)
    drafted = {o.person_id: o for o in session.exec(select(Outreach).where(Outreach.profile_id == p.id)).all()}
    return templates.TemplateResponse(request, "matches.html", {
        "p": p, "rows": rows, "labels": matcher.LABELS, "sectors": SECTORS, "stages": STAGES, "cities": CITIES,
        "f": {"sector": sector, "stage": stage, "city": city}, "drafted": drafted, "embeddings": embed.enabled(),
    })


@app.get("/people/{person_id}", response_class=HTMLResponse)
def person_drawer(request: Request, person_id: int, session: Session = Depends(get_session)):
    person = session.get(Person, person_id)
    if not person:
        raise HTTPException(404)
    company = session.get(Company, person.company_id)
    p = current_profile(session)
    res = matcher.score_person(p, person, company, matcher.user_text(p)) if p else None
    others = session.exec(select(Person).where(Person.company_id == company.id, Person.id != person.id)).all()
    return templates.TemplateResponse(request, "_person.html", {
        "person": person, "c": company, "res": res, "labels": matcher.LABELS, "others": others,
    })


# ---------- compose and send ----------

def _outreach_or_404(session: Session, oid: int) -> Outreach:
    o = session.get(Outreach, oid)
    if not o:
        raise HTTPException(404)
    return o


@app.post("/draft/{person_id}")
def draft(person_id: int, session: Session = Depends(get_session)):
    p = require_profile(session)
    person = session.get(Person, person_id)
    if not person:
        raise HTTPException(404)
    company = session.get(Company, person.company_id)
    res = matcher.score_person(p, person, company, matcher.user_text(p))
    facts = writer.build_facts(p, person, company, res["reasons"])
    out = writer.generate(facts)
    o = session.exec(select(Outreach).where(Outreach.profile_id == p.id, Outreach.person_id == person_id)
                     .order_by(Outreach.id.desc())).first()
    if not o or o.status != "Drafted":
        o = Outreach(profile_id=p.id, person_id=person_id, history=[{"status": "Drafted", "at": utcnow().isoformat()}])
    o.subject, o.body, o.flags, o.method = out["subject"], out["body"], out["flags"], out["method"]
    o.facts_json = {**facts, "_note": out["note"], "_attempts": out["attempts"]}
    o.updated_at = utcnow()
    session.add(o)
    session.commit()
    return RedirectResponse(f"/compose/{o.id}", status_code=303)


@app.get("/compose/{oid}", response_class=HTMLResponse)
def compose(request: Request, oid: int, session: Session = Depends(get_session)):
    o = _outreach_or_404(session, oid)
    person = session.get(Person, o.person_id)
    company = session.get(Company, person.company_id)
    return templates.TemplateResponse(request, "compose.html", {
        "o": o, "person": person, "c": company, "facts": {k: v for k, v in o.facts_json.items() if not k.startswith("_")},
        "note": o.facts_json.get("_note", ""), "preview": writer.highlight(o.subject + "\n\n" + o.body, o.flags),
        "words": writer.word_count(o.body), "max_words": writer.MAX_WORDS,
        "test_to": config.TEST_RECIPIENT or "you@localhost (no SMTP set, .eml file)",
        "smtp_ready": bool(config.SMTP_USER and config.SMTP_PASSWORD),
    })


def _save_and_check(o: Outreach, subject: str, body: str) -> None:
    if subject != o.subject or body != o.body:
        o.method = "edited" if o.method != "edited" else o.method
    o.subject, o.body = subject.strip(), body.strip()
    o.flags = writer.post_check(o.subject + "\n" + o.body, o.facts_json)
    o.updated_at = utcnow()


@app.post("/outreach/{oid}/check", response_class=HTMLResponse)
def check(request: Request, oid: int, subject: str = Form(...), body: str = Form(...),
          session: Session = Depends(get_session)):
    o = _outreach_or_404(session, oid)
    _save_and_check(o, subject, body)
    session.add(o)
    session.commit()
    return templates.TemplateResponse(request, "_flags.html", {
        "o": o, "preview": writer.highlight(o.subject + "\n\n" + o.body, o.flags),
        "words": writer.word_count(o.body), "max_words": writer.MAX_WORDS, "saved": True,
    })


@app.post("/send/{oid}", response_class=HTMLResponse)
def send(request: Request, oid: int, subject: str = Form(...), body: str = Form(...),
         session: Session = Depends(get_session)):
    o = _outreach_or_404(session, oid)
    _save_and_check(o, subject, body)
    person = session.get(Person, o.person_id)
    p = session.get(Profile, o.profile_id)
    result = sender.send(o.subject, o.body, p.name if p else "", person.email, person.name)
    if result["ok"]:
        now = utcnow()
        o.status, o.sent_at, o.sent_to = "Sent", now, result["to"]
        o.follow_up_on = date.today() + timedelta(days=config.FOLLOW_UP_DAYS)
        o.history = o.history + [{"status": "Sent", "at": now.isoformat(), "to": result["to"], "mode": result["mode"]}]
    session.add(o)
    session.commit()
    return templates.TemplateResponse(request, "_send_result.html", {"r": result, "o": o})


# ---------- tracker ----------

@app.get("/tracker", response_class=HTMLResponse)
def tracker(request: Request, sort: str = "updated", session: Session = Depends(get_session)):
    rows = []
    for o in session.exec(select(Outreach)).all():
        person = session.get(Person, o.person_id)
        if not person:
            continue  # founder removed from the database (e.g. company shut down)
        rows.append({"o": o, "person": person, "c": session.get(Company, person.company_id) if person else None})
    if sort == "status":
        rows.sort(key=lambda r: (OUTREACH_STATUSES.index(r["o"].status) if r["o"].status in OUTREACH_STATUSES else 99, r["o"].follow_up_on or date.max))
    elif sort == "follow_up":
        rows.sort(key=lambda r: (r["o"].follow_up_on is None, r["o"].follow_up_on or date.max))
    else:
        rows.sort(key=lambda r: r["o"].updated_at, reverse=True)
    counts = {s: sum(1 for r in rows if r["o"].status == s) for s in OUTREACH_STATUSES}
    return templates.TemplateResponse(request, "tracker.html", {"rows": rows, "sort": sort, "counts": counts,
                                                                "today": date.today()})


@app.patch("/outreach/{oid}", response_class=HTMLResponse)
def update_outreach(oid: int, status: Optional[str] = Form(None), follow_up_on: Optional[str] = Form(None),
                    notes: Optional[str] = Form(None), session: Session = Depends(get_session)):
    o = _outreach_or_404(session, oid)
    now = utcnow()
    if status is not None and status in OUTREACH_STATUSES and status != o.status:
        o.status = status
        o.history = o.history + [{"status": status, "at": now.isoformat()}]
    if follow_up_on is not None:
        o.follow_up_on = date.fromisoformat(follow_up_on) if follow_up_on else None
    if notes is not None:
        o.notes = notes
    o.updated_at = now
    session.add(o)
    session.commit()
    return HTMLResponse(f'<span class="text-xs text-emerald-600">saved {to_ist(now):%H:%M:%S}</span>')


@app.get("/health")
def health(session: Session = Depends(get_session)):
    return JSONResponse({
        "llm": llm.available(), "provider": config.LLM_PROVIDER, "model": config.LLM_MODEL, "embeddings": embed.enabled(),
        "safe_mode": config.SAFE_MODE, "smtp_configured": bool(config.SMTP_USER and config.SMTP_PASSWORD),
        "companies": len(session.exec(select(Company)).all()), "people": len(session.exec(select(Person)).all()),
        "matches_cached": len(session.exec(select(Match)).all()),
    })
