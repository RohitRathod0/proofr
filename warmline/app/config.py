"""Settings read from the environment (.env). No secrets live in the repo."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


DATA_DIR = ROOT / "data"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'warmline.db').as_posix()}")

# LLM. LLM_ENABLED=false gives template mode for free hosts.
# LLM_PROVIDER=ollama (default, local) or openai (any OpenAI-compatible endpoint, e.g.
# Groq's free tier serving open-weight models, for a hosted demo that cannot run Ollama).
LLM_ENABLED = _bool("LLM_ENABLED", True)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "openai/gpt-oss-20b")
LLM_MODEL = OPENAI_MODEL if LLM_PROVIDER == "openai" else OLLAMA_MODEL
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))

# Embeddings (sentence-transformers MiniLM). Falls back to token overlap if off.
EMBEDDINGS_ENABLED = _bool("EMBEDDINGS_ENABLED", True)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Sending. SAFE_MODE is on unless explicitly set to false.
SAFE_MODE = _bool("SAFE_MODE", True)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
TEST_RECIPIENT = os.getenv("TEST_RECIPIENT", "") or SMTP_USER
OUTBOX_DIR = DATA_DIR / "outbox"

FOLLOW_UP_DAYS = int(os.getenv("FOLLOW_UP_DAYS", "4"))
MAX_CV_BYTES = 5 * 1024 * 1024
