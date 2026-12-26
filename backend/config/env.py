"""Load backend/.env into the environment when Django starts (manage.py, wsgi.py).

Deliberately NOT called from settings.py: pytest imports settings but never manage.py,
so tests never see a developer's .env (or their real API keys).
Variables already set in the shell win over .env (override=False).
"""
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_env(path: Path = ENV_FILE) -> bool:
    """Returns True if a .env file was found and loaded. A missing file is fine."""
    return load_dotenv(path, override=False)
