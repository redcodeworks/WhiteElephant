"""Turn-order persistence. The queue rules live in ``whiteelephant.models.TurnQueue``."""

from sqlalchemy import select
from sqlmodel import Session

from whiteelephant.errors import RuleError
from whiteelephant.models import InsertMode, Turn, TurnQueue

from . import settings
from .session import session


def load_queue(s: Session) -> TurnQueue:
    return TurnQueue(s.scalars(select(Turn)))


def skip_turn(turn_id: int) -> None:
    with session() as s:
        s.get_one(Turn, turn_id).done = True


def shuffle_pending() -> None:
    with session() as s:
        load_queue(s).shuffle()


def insert_turn(player_id: int, mode: InsertMode | str) -> None:
    """Manually add a turn before, after, or in place of the current turn."""
    try:
        mode = InsertMode(mode)
    except ValueError:
        raise RuleError("Unknown position.") from None
    with session() as s:
        if settings.phase(s).is_over:
            raise RuleError("The game is over.")
        new, removed = load_queue(s).insert(player_id, mode)
        if removed:
            s.delete(removed)
        s.add(new)
