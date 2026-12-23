"""Validated local settings. Existing environment values override .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
# Choose the trust boundary before reading any local credentials.
DEMO_MODE = bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID")) or (
    os.getenv("BIOSEARCH_DEMO", "0") != "0"
)
if not DEMO_MODE:
    load_dotenv(ROOT / ".env")


def integer(name, default, low, high):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f"{name} must be an integer.") from None
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}.")
    return value


TIMEOUT = integer("BIOSEARCH_READ_TIMEOUT", 30, 1, 120)
ATTEMPTS = integer("BIOSEARCH_ATTEMPTS", 3, 1, 5)
CACHE_SECONDS = integer("BIOSEARCH_CACHE_SECONDS", 300, 0, 3600)
DB_WAIT = integer("BIOSEARCH_DB_WAIT", 15, 1, 60)
