"""CV extraction (rules path) and the SAFE_MODE guarantee."""
from conftest import FIXTURES

from app import config, cv, sender


def test_rules_extraction_from_pdf():
    text = cv.extract_text((FIXTURES / "sample_cv.pdf").read_bytes())
    prof, method = cv.extract_profile(text)
    assert method == "rules"  # LLM disabled in tests
    assert prof["name"] == "Asha Kulkarni"
    assert prof["email"] == "asha.kulkarni@example.com"
    assert prof["education"] == ["SPIT"]  # full name and alias collapse to one entry
    assert "Postman" in prof["companies"]
    assert {"python", "fastapi", "rag", "langgraph"} <= set(prof["skills"])
    assert "Multi-agent RAG assistant for support tickets" in prof["projects"]


def test_short_project_trims_tech_tails():
    assert cv.short_project("Voice agent for clinics - Whisper, TTS, Redis") == "Voice agent for clinics"
    assert cv.short_project("Chatbot: Python") == "Chatbot: Python"  # too short to trim


def test_safe_mode_never_addresses_the_founder(monkeypatch):
    monkeypatch.setattr(config, "SAFE_MODE", True)
    monkeypatch.setattr(config, "TEST_RECIPIENT", "me@example.com")
    msg, to = sender.build_message("Hello", "Body", "Asha", "founder@startup.in", "Founder Name")
    assert to == "me@example.com"
    assert msg["To"] == "me@example.com"
    assert msg["Subject"].startswith("[TEST] ")
    assert "founder@startup.in" not in msg["To"]
    assert "reply \"no\"" in msg.get_content()  # opt-out line


def test_send_without_smtp_writes_eml(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "SAFE_MODE", True)
    monkeypatch.setattr(config, "SMTP_USER", "")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "")
    monkeypatch.setattr(config, "OUTBOX_DIR", tmp_path)
    r = sender.send("Hi", "Body", "Asha", "founder@startup.in", "Founder")
    assert r["ok"] and r["mode"] == "eml" and r["to"] != "founder@startup.in"
    assert list(tmp_path.glob("*.eml"))


def test_real_mode_refuses_without_founder_email(monkeypatch):
    monkeypatch.setattr(config, "SAFE_MODE", False)
    r = sender.send("Hi", "Body", "Asha", "", "Founder")
    assert not r["ok"]


def test_short_project_trims_tool_lists_after_using():
    assert cv.short_project("Multi-agent RAG assistant for support tickets using LangGraph, Qdrant") == \
        "Multi-agent RAG assistant for support tickets"
    assert cv.short_project("Chatbot using rules") == "Chatbot using rules"  # lowercase tail kept
