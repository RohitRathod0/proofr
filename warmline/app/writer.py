"""Grounded email writer: facts sheet -> LLM (JSON) -> post-check -> one retry ->
template fallback. The post-check flags every capitalised word or number that is not
in the facts sheet, so hallucinated names and metrics are visible before sending."""
import html
import re

from app import embed, llm
from app.matcher import company_text
from app.models import Company, Person, Profile

MAX_WORDS = 120

ASKS = {
    "internship": "a 15-minute chat about engineering internships at {company}",
    "full-time": "a 15-minute chat about full-time engineering roles at {company}, or a pointer to the hiring lead",
}

# Words that may be capitalised without being facts.
GENERIC = set("""
i i'm i've i'd i'll hi hello hey dear thanks thank best regards cheers warmly sincerely p.s ps
ai ml llm llms api apis saas b2b ui ux cv india indian ok
monday tuesday wednesday thursday friday saturday sunday
""".split())

COMMON = set("""
a about after again all also am an and any are as at be because been before being both but by can could did do
does doing for from had has have having he her here hers him his how if in into is it its just let looking
lately me more most my no not now of on once only or our out over quick recently really saw she should since so
some still that the their them then there these they this those through to too under until up very was we were
what when where which while who whom why will with would you your yours yes given seeing reading noticed
congrats congratulations happy glad excited curious wondering hoping working building currently while
one two three
""".split())

SYSTEM = """You write short, honest cold emails from a student or early engineer to a startup founder.
Hard rules:
- Use ONLY facts from the FACTS JSON. Never add a company, person, college, number, product, metric, award or claim that is not in FACTS.
- Body: 120 words or fewer, plain text, no markdown, at most 3 short paragraphs.
- Start the body with "Hi <recipient first_name>," then ONE specific hook taken from "overlaps" or the recipient's product.
- Mention at most 2 of the sender's projects, briefly, using the wording in FACTS.
- End with exactly ONE ask: the "ask" in FACTS, phrased as a question.
- No flattery adjectives (amazing, incredible, impressive, inspiring, groundbreaking, visionary). No "I hope this email finds you well".
- Sign off with the sender's name only.
- Subject: under 8 words, specific, no clickbait.
Return JSON only: {"subject": "...", "body": "..."}"""


def _first(name: str) -> str:
    return name.split()[0] if name else ""


def _recent_fact(c: Company) -> str:
    m = re.match(r"\s*(.+?)\s*\((\d{4})\)", c.last_round or "")
    if m and "verify" not in c.last_round.lower():
        return f"{c.name} raised its {m.group(1)} round in {m.group(2)}"
    return ""


def build_facts(profile: Profile, person: Person, company: Company, reasons: list[str]) -> dict:
    ctext = company_text(company)
    vec = tuple(company.embedding) if company.embedding and embed.enabled() else None
    projects = sorted(profile.projects, key=lambda pr: -embed.similarity(pr, ctext, vec_b=vec))[:2]
    hay = (" ".join(company.tech_tags) + " " + company.one_liner).lower()
    direct = [s for s in profile.skills if len(s) > 1 and s.lower() in hay]
    rest = sorted((s for s in profile.skills if s not in direct), key=lambda s: -embed.similarity(s, ctext, vec_b=vec))
    skills = (direct + rest)[:3]
    ask_key = "full-time" if "full" in (profile.ask or "").lower() else "internship"
    return {
        "sender": {
            "name": profile.name,
            "college": profile.education[0] if profile.education else "",
            "target_role": profile.target_role,
            "projects": projects,
            "skills": skills,
        },
        "recipient": {
            "name": person.name,
            "first_name": _first(person.name),
            "role": person.role,
            "company": company.name,
            "product": company.one_liner,
            "recent_fact": _recent_fact(company),
            "city": company.hq_city,
        },
        "overlaps": reasons[:2],
        "ask": ASKS[ask_key].format(company=company.name),
    }


def _facts_vocab(facts: dict) -> set[str]:
    blob = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif x:
            blob.append(str(x))

    walk(facts)
    text = " ".join(blob).lower()
    vocab = set(re.findall(r"[a-z0-9][a-z0-9.+#&'-]*", text))
    vocab |= {w.strip(".'-") for w in vocab}
    # allow parts of hyphenated/dotted names, e.g. "smallest.ai" -> "smallest"
    for w in list(vocab):
        vocab.update(p for p in re.split(r"[.\-']", w) if p)
    return vocab


_TOKEN_RE = re.compile(r"[A-Z][A-Za-z0-9.+#&'’-]*[A-Za-z0-9+#]|[A-Z]|\d[\d,.%]*")


def post_check(text: str, facts: dict) -> list[str]:
    """Capitalised tokens and numbers in `text` that are not in the facts sheet."""
    vocab = _facts_vocab(facts)
    flags: list[str] = []
    for m in _TOKEN_RE.finditer(text):
        tok = m.group(0)
        norm = tok.lower().replace("’", "'").rstrip(".,")
        norm = re.sub(r"'s$", "", norm)
        if norm in vocab or norm in GENERIC:
            continue
        before = text[: m.start()].rstrip()
        sentence_start = not before or before[-1] in ".!?:\n" or before.endswith(",\n")
        if (sentence_start or m.start() == 0) and norm in COMMON:
            continue
        if norm in COMMON and len(norm) <= 3:
            continue
        parts = [p for p in re.split(r"[.\-'&]", norm) if p]
        if parts and all(p in vocab or p in GENERIC for p in parts):
            continue
        if tok not in flags:
            flags.append(tok)
    return flags


def word_count(body: str) -> int:
    return len(re.findall(r"\b\w[\w'’-]*\b", body))


def highlight(text: str, flags: list[str]) -> str:
    """HTML-escaped text with flagged tokens wrapped in <mark>."""
    out = html.escape(text)
    for f in sorted(set(flags), key=len, reverse=True):
        esc = html.escape(f)
        out = re.sub(rf"(?<![\w>]){re.escape(esc)}(?![\w<])", f"<mark>{esc}</mark>", out)
    return out


def template(facts: dict) -> dict:
    s, r = facts["sender"], facts["recipient"]
    hook = ""
    for reason in facts["overlaps"]:
        if reason.startswith("Both from "):
            hook = f"We are both from {reason[len('Both from '):]}, so I wanted to write to you directly."
            break
        if reason.startswith("Both worked at "):
            hook = f"We have both worked at {reason[len('Both worked at '):]}, so I wanted to write to you directly."
            break
    if not hook:
        prod = r["product"][0].lower() + r["product"][1:] if r["product"] else "what you are building"
        hook = f"I have been following {r['company']}, which builds {prod.rstrip('.')}."
    intro = f"I am {s['name']}" + (f", a student at {s['college']}" if s["college"] else "") + "."
    proj = ""
    if s["projects"]:
        proj = "I built " + " and ".join(s["projects"][:2]).rstrip(".") + "."
    skills = f" I mostly work with {', '.join(s['skills'])}." if s["skills"] else ""
    body = (
        f"Hi {r['first_name']},\n\n{hook}\n\n{intro} {proj}{skills} "
        f"That is close to the problem {r['company']} is solving.\n\n"
        f"Would you be open to {facts['ask']}?\n\nThanks,\n{s['name']}"
    )
    subject = f"{s['college'] + ' student' if s['college'] else s['name']} and {r['company']}"
    return {"subject": subject, "body": body}


def _user_prompt(facts: dict, feedback: str = "") -> str:
    import json

    p = "FACTS:\n" + json.dumps(facts, indent=2, ensure_ascii=False)
    if feedback:
        p += "\n\nYour previous draft broke the rules: " + feedback + " Rewrite it and fix this."
    return p


def generate(facts: dict) -> dict:
    """Returns {subject, body, flags, method, attempts, note}."""
    feedback = ""
    for attempt in (1, 2):
        data = llm.chat_json(SYSTEM, _user_prompt(facts, feedback), temperature=0.4)
        if not data:
            break  # LLM unavailable or broken; go to template
        subject = str(data.get("subject") or "").strip()
        body = str(data.get("body") or "").strip()
        if not subject or not body:
            feedback = "subject or body was empty."
            continue
        flags = post_check(subject + "\n" + body, facts)
        n = word_count(body)
        if not flags and n <= MAX_WORDS:
            return {"subject": subject, "body": body, "flags": [], "method": "llm", "attempts": attempt, "note": ""}
        problems = []
        if flags:
            problems.append(f"it used words that are not in FACTS: {', '.join(flags)}.")
        if n > MAX_WORDS:
            problems.append(f"the body was {n} words; the limit is {MAX_WORDS}.")
        feedback = " ".join(problems)
        if attempt == 2 and not flags:
            # Only too long: keep the grounded draft, warn the user.
            return {"subject": subject, "body": body, "flags": [], "method": "llm", "attempts": 2,
                    "note": f"Draft is {n} words, over the {MAX_WORDS}-word limit. Trim before sending."}
    t = template(facts)
    note = "LLM unavailable, used the template." if not feedback else f"LLM draft failed the grounding check twice ({feedback}) Used the template."
    return {**t, "flags": post_check(t["subject"] + "\n" + t["body"], facts), "method": "template",
            "attempts": 0 if not feedback else 2, "note": note}
