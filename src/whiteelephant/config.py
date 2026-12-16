"""Environment-based configuration, loaded from the project's ``.env`` file."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Real environment variables win over values in .env.
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DATABASE_PATH = "white_elephant.db"

MAX_STEALS = int(os.environ.get("MAX_STEALS", "3"))
TILE_HEIGHT = int(os.environ.get("TILE_HEIGHT", "230"))


def database_path() -> Path:
    """Location of the SQLite file. Read on every call so tests can override the variable."""
    path = Path(os.environ.get("DATABASE_PATH", DEFAULT_DATABASE_PATH)).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path
