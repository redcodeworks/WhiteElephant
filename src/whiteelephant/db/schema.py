from sqlalchemy import inspect, text
from sqlmodel import SQLModel

import whiteelephant.models  # noqa: F401  (registers the tables)

from .session import engine


def init() -> None:
    """Create tables if needed and migrate older databases."""
    eng = engine()
    SQLModel.metadata.create_all(eng)
    columns = {c["name"] for c in inspect(eng).get_columns("gifts")}
    if "final_stolen" not in columns:
        with eng.begin() as c:
            c.execute(text("ALTER TABLE gifts ADD COLUMN final_stolen INTEGER NOT NULL DEFAULT 0"))
