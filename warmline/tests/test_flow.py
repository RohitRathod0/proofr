"""The whole user flow through HTTP: onboard -> profile -> matches -> drawer -> draft
-> fact check -> safe send -> tracker."""
import html
import re

from conftest import FIXTURES


def test_end_to_end(client):
    assert client.get("/").status_code == 200

    with open(FIXTURES / "sample_cv.pdf", "rb") as f:
        r = client.post("/onboard", files={"cv_file": ("cv.pdf", f, "application/pdf")},
                        data={"target_role": "AI engineer", "sectors": ["AI agents and tooling", "AI infrastructure"],
                              "location_pref": "Bangalore", "ask": "internship"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/profile"

    r = client.get("/profile")
    assert r.status_code == 200 and "Asha Kulkarni" in r.text

    # edit chips: add a skill; edits feed the next ranking
    r = client.post("/profile", data={
        "name": "Asha Kulkarni", "email": "asha@example.com", "target_role": "AI engineer", "location_pref": "Bangalore",
        "ask": "internship", "sectors": ["AI agents and tooling"], "education": '["SPIT"]', "companies": '["Postman"]',
        "skills": '["python", "llm", "agents", "kubernetes"]',
        "projects": '["Multi-agent RAG assistant for support tickets"]', "interests": "[]",
    }, follow_redirects=False)
    assert r.status_code == 303

    r = client.get("/matches")
    assert r.status_code == 200
    ids = re.findall(r'hx-get="/people/(\d+)"', r.text)
    assert 0 < len(ids) <= 20

    assert client.get(f"/people/{ids[0]}").status_code == 200

    r = client.post(f"/draft/{ids[0]}", follow_redirects=False)
    assert r.status_code == 303
    oid = r.headers["location"].rsplit("/", 1)[1]

    r = client.get(f"/compose/{oid}")
    assert r.status_code == 200
    subject = html.unescape(re.search(r'name="subject" value="([^"]*)"', r.text).group(1))
    body = html.unescape(re.search(r'<textarea name="body"[^>]*>(.*?)</textarea>', r.text, re.S).group(1))
    assert "Grounded" in r.text  # template draft passes its own check

    r = client.post(f"/outreach/{oid}/check", data={"subject": subject, "body": body + "\nI interned at Stripe."})
    assert "<mark>Stripe</mark>" in r.text

    r = client.post(f"/send/{oid}", data={"subject": subject, "body": body})
    assert r.status_code == 200 and "me@example.com" in r.text

    r = client.patch(f"/outreach/{oid}", data={"status": "Replied", "notes": "asked for CV", "follow_up_on": "2026-12-20"})
    assert r.status_code == 200
    for sort in ("updated", "status", "follow_up"):
        r = client.get(f"/tracker?sort={sort}")
        assert r.status_code == 200 and "asked for CV" in r.text

    health = client.get("/health").json()
    assert health["safe_mode"] is True and health["companies"] >= 30


def test_filters(client):
    # runs after test_end_to_end, so a profile exists
    r = client.get("/matches?sector=Dev+tools")
    assert r.status_code == 200
    meta = re.findall(r'<div class="text-xs text-stone-500 mt-0.5">([^<]+)</div>', r.text)
    assert meta and all(m.startswith("Dev tools ·") for m in meta)
