"""CSV -> SQLite, plus company embeddings and email-finder results.

    python scripts/seed.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session  # noqa: E402

from app.models import engine, init_db  # noqa: E402
from app.seeding import load  # noqa: E402

if __name__ == "__main__":
    init_db()
    with Session(engine) as s:
        print(load(s))
