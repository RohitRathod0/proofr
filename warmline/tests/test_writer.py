"""Grounding: the post-check must catch invented names and numbers, and must not
flag the template's own wording."""
from app import writer
from app.models import Company, Person


def _facts(hooks=None):
    return {
        "sender": {"name": "Asha Kulkarni", "college": "SPIT", "target_role": "AI engineer",
                   "projects": ["multi-agent RAG assistant for support tickets"], "skills": ["python", "llm"]},
        "recipient": {"name": "Soham Ganatra", "first_name": "Soham", "role": "Co-founder & CEO", "company": "Composio",
                      "product": "Integration and tool-calling platform for AI agents",
                      "recent_fact": "Composio raised its Series A round in 2025", "city": "Bangalore"},
        "hooks": hooks if hooks is not None else ["We both studied at SPIT"],
        "ask": "a 15-minute chat about engineering internships at Composio",
    }


def test_post_check_flags_invented_entities_and_numbers():
    facts = _facts()
    text = "Hi Soham,\n\nI loved your talk at Google I/O. Composio grew 300% after the Series A in 2025."
    flags = writer.post_check(text, facts)
    assert "Google" in flags
    assert "300%" in flags
    assert "Composio" not in flags and "2025" not in flags and "Soham" not in flags


def test_post_check_passes_grounded_text():
    facts = _facts()
    text = ("Hi Soham,\n\nWe both studied at SPIT. Recently I built a multi-agent RAG assistant for support "
            "tickets, close to what Composio builds.\n\nWould you be open to a 15-minute chat?\n\nThanks,\nAsha Kulkarni")
    assert writer.post_check(text, facts) == []


def test_template_is_grounded_and_short():
    for hooks in (["We both studied at SPIT"], []):
        facts = _facts(hooks)
        t = writer.template(facts)
        assert writer.post_check(t["subject"] + "\n" + t["body"], facts) == []
        assert writer.word_count(t["body"]) <= writer.MAX_WORDS
        assert t["body"].startswith("Hi Soham,\n\n")
        assert t["body"].endswith("Thanks,\nAsha Kulkarni")


def test_generate_falls_back_to_template_without_llm():
    out = writer.generate(_facts())
    assert out["method"] == "template"
    assert out["flags"] == []


def test_finish_body_normalises_greeting_and_signoff():
    body = "Hi Soham, We both studied at SPIT.\n\n\n\nWould you chat?\n\nBest regards,\nAsha Kulkarni"
    out = writer.finish_body(body, "Asha Kulkarni")
    assert out == "Hi Soham,\n\nWe both studied at SPIT.\n\nWould you chat?\n\nThanks,\nAsha Kulkarni"


def test_hooks_are_first_person_and_skip_non_reasons():
    c = Company(id=1, name="Composio", hiring_url="https://composio.dev/careers")
    assert writer.to_hook("Both from SPIT", c) == "We both studied at SPIT"
    assert writer.to_hook("Both worked at Postman", c) == "We have both worked at Postman"
    assert writer.to_hook("You built Multi-agent RAG; they build agent tools", c).startswith("I built multi-agent RAG")
    assert writer.to_hook("AI agents and tooling is on your list", c) == ""


def test_build_facts_only_contains_profile_and_record_data(demo_profile):
    c = Company(id=1, name="Composio", one_liner="Tool-calling platform for AI agents", tech_tags=["python", "llm"],
                last_round="Series A (2025)", hq_city="Bangalore", hiring_url="x")
    p = Person(id=1, company_id=1, name="Soham Ganatra", role="CEO")
    facts = writer.build_facts(demo_profile, p, c, ["Both from SPIT", "Hiring, Series A, Bangalore"])
    assert facts["recipient"]["recent_fact"] == "Composio raised its Series A round in 2025"
    assert facts["hooks"][0] == "We both studied at SPIT"
    assert set(facts["sender"]["skills"]) <= set(demo_profile.skills)
    assert len(facts["sender"]["projects"]) <= 2


def test_unverified_round_is_not_a_fact():
    c = Company(id=1, name="FinBox", last_round="Series A (verify)")
    assert writer._recent_fact(c) == ""


def test_highlight_escapes_html():
    out = writer.highlight("Hi <b>Bob</b> at Google", ["Google"])
    assert "<mark>Google</mark>" in out and "&lt;b&gt;" in out
