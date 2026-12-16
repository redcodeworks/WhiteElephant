"""Read-only queries used to render the UI."""

from sqlalchemy import select

from whiteelephant.models import Gift, Player, Turn

from .session import session


def players() -> list[Player]:
    with session() as s:
        return list(s.scalars(select(Player).order_by(Player.name)))


def gifts() -> list[Gift]:
    with session() as s:
        return list(s.scalars(select(Gift).order_by(Gift.id)))


def turns() -> list[Turn]:
    """All turns: pending first (in play order), then completed."""
    with session() as s:
        return list(s.scalars(select(Turn).order_by(Turn.done, Turn.seq, Turn.id)))
