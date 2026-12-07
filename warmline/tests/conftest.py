"""Test env: template mode, token-overlap similarity, temp SQLite, no SMTP.
Set before any app import, because app.config reads the environment at import time."""
import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="warmline-test-")
os.environ.update(
    LLM_ENABLED="false",
    EMBEDDINGS_ENABLED="false",
    SAFE_MODE="true",
    SMTP_USER="",
    SMTP_PASSWORD="",
    TEST_RECIPIENT="me@example.com",
    DATABASE_URL=f"sqlite:///{_tmp}/test.db",
)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import pytest  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app import config
    from app.main import app

    config.OUTBOX_DIR = Path(_tmp) / "outbox"
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def demo_profile():
    from app.models import Profile

    return Profile(
        id=None, name="Asha Kulkarni", education=["Sardar Patel Institute of Technology"], companies=["Postman"],
        skills=["python", "typescript", "llm", "rag", "agents", "fastapi"],
        projects=["Multi-agent RAG assistant for support tickets", "Voice agent for clinic appointment booking"],
        interests=["agentic systems"], target_role="AI engineer", sectors=["AI agents and tooling"],
        location_pref="Bangalore", ask="internship",
    )
