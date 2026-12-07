"""CV PDF -> text -> profile JSON. LLM extraction first; a regex and dictionary
fallback always runs and fills anything the LLM missed.

    python -m app.cv path/to/cv.pdf
"""
import io
import json
import re
import sys

from pypdf import PdfReader

from app import llm
from app.aliases import COMPANIES, clean, find_colleges_in, find_skills_in, normalize_college, normalize_company

PROFILE_KEYS = ["name", "email", "education", "companies", "skills", "projects", "interests"]

SYSTEM = """You extract structured data from a CV. Return ONLY a JSON object with keys:
"name" (string), "email" (string), "education" (list of institution names, e.g. "Sardar Patel Institute of Technology"),
"companies" (list of employer or internship company names, no roles), "skills" (list of short technical skills, lowercase),
"projects" (list of short project titles, each with a few words of what it does, max 12 words each),
"interests" (list of short domain interests such as "agentic systems" or "fintech").
Use only what is written in the CV. If a field is missing, return an empty string or list. No commentary."""


def extract_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = [(p.extract_text() or "") for p in reader.pages]
    return "\n".join(pages).strip()


_SECTION_RE = re.compile(
    r"^\s*(education|experience|work experience|internships?|projects?|skills|technical skills|achievements|"
    r"certifications|publications|extracurricular|positions of responsibility|interests|summary|about)\s*:?\s*$",
    re.I,
)


def _sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"_top": []}
    cur = "_top"
    for line in text.splitlines():
        m = _SECTION_RE.match(line)
        if m:
            cur = m.group(1).lower()
            out.setdefault(cur, [])
            continue
        if line.strip():
            out.setdefault(cur, []).append(line.strip())
    return out


def _section(secs: dict, *names: str) -> list[str]:
    lines: list[str] = []
    for k, v in secs.items():
        if any(k.startswith(n) for n in names):
            lines += v
    return lines


def fallback_extract(text: str) -> dict:
    secs = _sections(text)
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    name = ""
    for line in secs.get("_top", [])[:5]:
        if re.fullmatch(r"[A-Za-z][A-Za-z .'-]{2,40}", line) and "@" not in line:
            name = line.title() if line.isupper() else line
            break

    education = find_colleges_in(text)
    for line in _section(secs, "education"):
        if re.search(r"(university|institute|college|iit|nit|iiit|bits)", line, re.I) and len(line) < 120:
            inst = re.split(r"\s[-|–—]\s|,|\d{4}", line)[0].strip()
            key = normalize_college(inst)
            if inst and not any(key == normalize_college(e) or clean(inst) in clean(e) or clean(e) in clean(inst)
                                for e in education):
                education.append(inst)

    companies: list[str] = []
    exp = "\n".join(_section(secs, "experience", "work experience", "internship"))
    for canon, aliases in COMPANIES.items():
        if any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", exp.lower()) for a in aliases):
            companies.append(canon)
    for m in re.finditer(
        r"(?:intern|engineer|developer|analyst|researcher|associate)\w*\s*(?:at|@|,|\||-|–|—)\s*([A-Z][\w&.]*(?:\s[A-Z][\w&.]*){0,3})",
        exp,
    ):
        c = m.group(1).strip(" .")
        if c and normalize_company(c) not in {normalize_company(x) for x in companies}:
            companies.append(c)

    projects = []
    for line in _section(secs, "project"):
        if not line.startswith(("•", "-", "*", "●", "▪")) and 3 <= len(line) <= 90 and not line.endswith("."):
            projects.append(re.split(r"\s[|–—]\s|\s\(", line)[0].strip())
    interests = []
    low = text.lower()
    for kw in ["agentic", "multi-agent", "rag", "llm", "fintech", "computer vision", "nlp", "developer tools", "devtools", "voice", "open source", "web3", "robotics"]:
        if kw in low:
            interests.append(kw)
    return {
        "name": name,
        "email": email.group(0) if email else "",
        "education": education[:4],
        "companies": companies[:8],
        "skills": find_skills_in(text),
        "projects": projects[:6],
        "interests": interests[:6],
    }


def _clean_list(v) -> list[str]:
    if isinstance(v, str):
        v = [x for x in re.split(r"[,;\n]", v)]
    if not isinstance(v, list):
        return []
    out, seen = [], set()
    for x in v:
        if isinstance(x, dict):
            x = x.get("name") or x.get("title") or x.get("institution") or x.get("company") or ""
        x = str(x).strip(" -•\t")
        if x and x.lower() not in seen and len(x) < 120:
            seen.add(x.lower())
            out.append(x)
    return out


def llm_extract(text: str) -> dict | None:
    data = llm.chat_json(SYSTEM, "CV text:\n\n" + text[:12000], temperature=0.0)
    if not data:
        return None
    out = {"name": str(data.get("name") or "").strip(), "email": str(data.get("email") or "").strip()}
    for k in PROFILE_KEYS[2:]:
        out[k] = _clean_list(data.get(k))
    if not out["skills"] and not out["education"]:
        return None
    return out


def extract_profile(text: str) -> tuple[dict, str]:
    """Returns (profile_dict, method) where method is 'llm+rules' or 'rules'."""
    rules = fallback_extract(text)
    got = llm_extract(text) if text else None
    if not got:
        return rules, "rules"
    merged = dict(got)
    merged["name"] = got["name"] or rules["name"]
    if merged["name"].isupper():
        merged["name"] = merged["name"].title()
    merged["email"] = got["email"] or rules["email"]
    skills_lower = {s.lower() for s in got["skills"]}
    merged["skills"] = [s.lower() for s in got["skills"]] + [s for s in rules["skills"] if s not in skills_lower]
    keyers = {
        "education": normalize_college,
        "companies": normalize_company,
        "projects": lambda x: " ".join(clean(x).split()[:4]),
        "interests": clean,
    }
    for k, key in keyers.items():
        merged[k] = _union(got[k], rules[k], key)
    merged["projects"] = [short_project(x) for x in merged["projects"]][:6]
    return merged, "llm+rules"


def _union(primary: list[str], extra: list[str], key) -> list[str]:
    """primary first, then anything from extra whose normalised key is new."""
    out, seen = [], set()
    for x in primary + extra:
        k = key(x)
        if k and k not in seen:
            seen.add(k)
            out.append(x)
    return out


def short_project(title: str) -> str:
    """'Voice agent for clinics - Whisper, TTS, Redis' -> 'Voice agent for clinics'.
    Tech lists after a dash or colon read badly inside an email sentence."""
    head = re.split(r"\s+[–—|-]\s+|:\s+|\s+\(|\s+(?:using|with|built with|in)\s+(?=[A-Z])", title, maxsplit=1)[0].strip(" .")
    return head if len(head.split()) >= 2 else title.strip()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python -m app.cv path/to/cv.pdf")
        sys.exit(1)
    raw = open(sys.argv[1], "rb").read()
    txt = extract_text(raw)
    prof, method = extract_profile(txt)
    print(json.dumps({"method": method, **prof}, indent=2))
