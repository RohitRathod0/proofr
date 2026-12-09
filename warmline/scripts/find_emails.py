"""Founder email finder: pattern candidates -> MX lookup -> catch-all test -> SMTP RCPT probe.
No message is ever sent: the probe stops after RCPT TO and QUITs.

    python scripts/find_emails.py --limit 20            # full run (needs outbound port 25)
    python scripts/find_emails.py --limit 20 --no-smtp  # MX + patterns only
    python scripts/find_emails.py --ids 1,2,7

Writes data/email_results.csv and data/email_results_summary.md.
Re-run `python scripts/seed.py` afterwards to load the results into the app.
"""
import argparse
import csv
import os
import random
import re
import smtplib
import socket
import string
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import dns.exception
import dns.resolver

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Ordered by prior for small Indian startups: first@ is the most common.
PATTERNS = [
    ("first", "{f}"),
    ("first.last", "{f}.{l}"),
    ("firstlast", "{f}{l}"),
    ("f.last", "{fi}.{l}"),
    ("flast", "{fi}{l}"),
    ("first_last", "{f}_{l}"),
    ("firstl", "{f}{li}"),
    ("last", "{l}"),
]
EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def name_parts(full: str) -> dict:
    parts = [re.sub(r"[^a-z]", "", p) for p in fold(full).split()]
    parts = [p for p in parts if p]
    f = parts[0] if parts else ""
    l = parts[-1] if len(parts) > 1 else ""
    return {"f": f, "l": l, "fi": f[:1], "li": l[:1]}


def candidates(full: str, domain: str, preferred: str | None = None) -> list[tuple[str, str]]:
    np_ = name_parts(full)
    out, seen = [], set()
    order = sorted(PATTERNS, key=lambda p: 0 if p[0] == preferred else 1)
    for key, tmpl in order:
        if ("{l}" in tmpl or "{li}" in tmpl) and not np_["l"]:
            continue
        local = tmpl.format(**np_)
        email = f"{local}@{domain}"
        if local and email not in seen and EMAIL_RE.match(email):
            seen.add(email)
            out.append((key, email))
    return out


def infer_pattern(known_emails: str) -> tuple[str | None, str]:
    """known_emails: 'Full Name <addr>; Other Name <addr2>' from public pages."""
    for m in re.finditer(r"([^<;]+?)\s*<([^>]+)>", known_emails or ""):
        name, addr = m.group(1).strip(), m.group(2).strip().lower()
        local = addr.split("@")[0]
        np_ = name_parts(name)
        for key, tmpl in PATTERNS:
            if ("{l}" in tmpl or "{li}" in tmpl) and not np_["l"]:
                continue
            if tmpl.format(**np_) == local:
                return key, f"{name} <{addr}>"
    return None, ""


def mx_lookup(domain: str) -> list[str]:
    try:
        ans = dns.resolver.resolve(domain, "MX", lifetime=8)
        return [str(r.exchange).rstrip(".") for r in sorted(ans, key=lambda r: r.preference)]
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.Timeout):
        return []


def provider(mx: list[str]) -> str:
    joined = " ".join(mx).lower()
    if "google" in joined:
        return "google"
    if "outlook.com" in joined or "protection.outlook" in joined:
        return "microsoft"
    if "zoho" in joined:
        return "zoho"
    return "other" if mx else "none"


def port25_open(host: str, timeout: float = 8) -> bool:
    try:
        with socket.create_connection((host, 25), timeout=timeout):
            return True
    except OSError:
        return False


class Prober:
    """One SMTP session per domain. RCPT only; never DATA."""

    def __init__(self, host: str, helo: str, mail_from: str, delay: float, timeout: float = 15):
        self.host, self.helo, self.mail_from, self.delay, self.timeout = host, helo, mail_from, delay, timeout
        self.smtp: smtplib.SMTP | None = None
        self.probes = 0

    def __enter__(self):
        self.smtp = smtplib.SMTP(timeout=self.timeout)
        self.smtp.connect(self.host, 25)
        self.smtp.ehlo(self.helo)
        code, _ = self.smtp.mail(self.mail_from)
        if code != 250:
            raise smtplib.SMTPSenderRefused(code, b"MAIL FROM refused", self.mail_from)
        return self

    def rcpt(self, addr: str) -> tuple[int, str]:
        if self.probes:
            time.sleep(self.delay)  # throttle per domain
        self.probes += 1
        code, msg = self.smtp.rcpt(addr)
        return code, msg.decode(errors="ignore")[:120]

    def __exit__(self, *exc):
        try:
            if self.smtp:
                self.smtp.quit()
        except Exception:  # noqa: BLE001
            pass


def confidence(status: str, evidence: bool) -> str:
    if status == "verified":
        return "high"
    if status == "catch_all":
        return "medium" if evidence else "low"
    if status == "unverified":
        return "medium" if evidence else "low"
    return "low" if status == "unknown" else ""


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--ids", default="", help="comma-separated person ids")
    ap.add_argument("--no-smtp", action="store_true", help="skip SMTP probing (MX + patterns only)")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between probes on one domain")
    ap.add_argument("--mail-from", default=os.getenv("PROBE_MAIL_FROM") or os.getenv("SMTP_USER") or "verify@example.com")
    ap.add_argument("--helo", default=os.getenv("PROBE_HELO") or socket.getfqdn() or "localhost")
    ap.add_argument("--out", default=str(DATA / "email_results.csv"))
    args = ap.parse_args()

    companies = {r["id"]: r for f in ("startups.csv", "yc_startups.csv") if (DATA / f).exists() for r in read_csv(DATA / f)}
    people = [r for f in ("people.csv", "yc_people.csv") if (DATA / f).exists() for r in read_csv(DATA / f)]
    if args.ids:
        want = {x.strip() for x in args.ids.split(",")}
        people = [p for p in people if p["id"] in want]
    else:
        people = people[: args.limit]

    by_domain: dict[str, list[dict]] = defaultdict(list)
    for p in people:
        by_domain[companies[p["company_id"]]["domain"]].append(p)

    smtp_on = not args.no_smtp
    smtp_note = "SMTP disabled by --no-smtp" if not smtp_on else ""
    started = time.time()
    rows, total_probes = [], 0

    for domain, group in by_domain.items():
        comp = companies[group[0]["company_id"]]
        pattern, evidence = infer_pattern(comp.get("known_emails", ""))
        mx = mx_lookup(domain)
        prov = provider(mx)
        print(f"[{domain}] MX={mx[:2] or 'none'} provider={prov} pattern={pattern or 'prior'}")

        if smtp_on and mx and total_probes == 0 and not port25_open(mx[0]):
            smtp_on = False
            smtp_note = f"outbound port 25 blocked from this network (tested {mx[0]}); ran MX and pattern checks only"
            print("  ! " + smtp_note)

        catch_all = ""
        session_err = ""
        results: dict[str, dict] = {}
        if not mx:
            for p in group:
                results[p["id"]] = {"status": "invalid", "best": "", "codes": "", "tried": 0, "notes": "no MX record"}
        elif smtp_on:
            try:
                with Prober(mx[0], args.helo, args.mail_from, args.delay) as pr:
                    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=10)) + "@" + domain
                    code, msg = pr.rcpt(rand)
                    catch_all = "yes" if code == 250 else ("no" if 500 <= code < 600 else "unknown")
                    print(f"  catch-all probe {rand}: {code}")
                    for p in group:
                        cands = candidates(p["name"], domain, pattern)
                        if catch_all == "yes":
                            results[p["id"]] = {"status": "catch_all", "best": cands[0][1], "codes": "", "tried": 0,
                                                "notes": "domain accepts any address", "pattern": cands[0][0]}
                            continue
                        codes, found = [], None
                        for key, email in cands:
                            c, _m = pr.rcpt(email)
                            codes.append(f"{email.split('@')[0]}:{c}")
                            if c == 250:
                                found = (key, email)
                                break
                        if found:
                            status, best, note = "verified", found[1], "RCPT 250"
                        elif all(x.endswith((":550", ":551", ":553", ":554")) for x in codes):
                            status, best, note = "invalid", "", f"all {len(codes)} candidates rejected"
                        else:
                            status, best, note = "unknown", cands[0][1], "server gave no clear answer (4xx/greylist)"
                        if prov == "microsoft" and status == "verified":
                            status, note = "unknown", "Microsoft 365 answers are unreliable; treat as unknown"
                        results[p["id"]] = {"status": status, "best": best, "codes": " ".join(codes), "tried": len(codes),
                                            "notes": note, "pattern": found[0] if found else (cands[0][0] if best else "")}
                    total_probes += pr.probes
            except (OSError, smtplib.SMTPException) as e:
                session_err = f"SMTP session failed: {e.__class__.__name__}: {str(e)[:80]}"
                print("  ! " + session_err)
        for p in group:
            if p["id"] in results:
                continue
            cands = candidates(p["name"], domain, pattern)
            results[p["id"]] = {"status": "unverified", "best": cands[0][1] if cands else "", "codes": "", "tried": 0,
                                "notes": session_err or smtp_note or "not probed", "pattern": cands[0][0] if cands else ""}

        for p in group:
            r = results[p["id"]]
            has_evidence = bool(pattern) and r.get("pattern") == pattern
            method = "pattern " + (r.get("pattern") or "-") + (" (public evidence)" if has_evidence else " (prior)")
            if r["status"] == "verified":
                method += " + SMTP RCPT 250"
            elif r["status"] == "catch_all":
                method += " + catch-all domain"
            elif mx:
                method += " + MX ok"
            rows.append({
                "person_id": p["id"], "name": p["name"], "company": comp["name"], "domain": domain,
                "mx_host": mx[0] if mx else "", "mx_provider": prov, "catch_all": catch_all,
                "pattern_evidence": evidence, "best_email": r["best"], "status": r["status"],
                "confidence": confidence(r["status"], has_evidence), "method": method,
                "smtp_codes": r["codes"], "candidates_tried": r["tried"], "notes": r["notes"],
                "checked_at": datetime.now().isoformat(timespec="seconds"),
            })

    out = Path(args.out)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    elapsed = time.time() - started
    status_counts = Counter(r["status"] for r in rows)
    prov_counts = Counter(r["mx_provider"] for r in {r["domain"]: r for r in rows}.values())
    lines = [
        f"# Email finder run, {datetime.now():%Y-%m-%d %H:%M}",
        "",
        f"- Founders: {len(rows)} across {len(by_domain)} domains",
        f"- SMTP probing: {'on' if smtp_on else 'off'}{' (' + smtp_note + ')' if smtp_note else ''}",
        f"- SMTP probes sent (RCPT only, no mail): {total_probes}",
        f"- Wall time: {elapsed:.0f} s",
        "",
        "| Status | Founders |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in status_counts.most_common()],
        "",
        "| Mail provider (by domain) | Domains |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in prov_counts.most_common()],
    ]
    summary = "\n".join(lines) + "\n"
    (DATA / "email_results_summary.md").write_text(summary, encoding="utf-8")
    print("\n" + summary)
    print(f"Wrote {out}. Run `python scripts/seed.py` to load results into the app.")


if __name__ == "__main__":
    sys.exit(main())
