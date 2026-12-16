"""Snapshot of the database state, loaded once per Streamlit rerun."""

from dataclasses import dataclass

from whiteelephant import db
from whiteelephant.models import Gift, Phase, Player, Turn


@dataclass
class Ctx:
    players: list[Player]
    gifts: list[Gift]
    turns: list[Turn]
    phase: Phase
    lock_on: bool

    @classmethod
    def load(cls) -> Ctx:
        return cls(
            players=db.players(),
            gifts=db.gifts(),
            turns=db.turns(),
            phase=db.phase(),
            lock_on=db.lock_enabled(),
        )

    @property
    def id_by_name(self) -> dict[str, int]:
        return {p.name: p.id for p in self.players}

    @property
    def names(self) -> list[str]:
        return [p.name for p in self.players]

    @property
    def pending(self) -> list[Turn]:
        return [t for t in self.turns if t.pending]

    @property
    def done(self) -> list[Turn]:
        return [t for t in self.turns if not t.pending]

    @property
    def current_turn(self) -> Turn | None:
        return next((t for t in self.turns if t.pending), None)
