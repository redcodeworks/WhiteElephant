"""The turn order as a plain in-memory object: all queue rules, no database access.

Methods mutate the ``Turn`` objects they were given and return any *new* turns (and, for
``insert``, the turn that was removed) so the caller can persist them.
"""

import random
from collections.abc import Iterable

from whiteelephant.errors import RuleError

from .enums import InsertMode, TurnKind
from .turn import Turn


def _order(turn: Turn) -> tuple[int, int]:
    return turn.seq, turn.id or 0


class TurnQueue:
    def __init__(self, turns: Iterable[Turn]) -> None:
        self._turns = list(turns)

    @classmethod
    def fresh(cls, player_ids: Iterable[int]) -> list[Turn]:
        """A brand-new original turn order, one turn per player."""
        return [Turn(player_id=pid, seq=seq) for seq, pid in enumerate(player_ids, 1)]

    @property
    def pending(self) -> list[Turn]:
        """Pending turns in play order."""
        return sorted((t for t in self._turns if t.pending), key=_order)

    @property
    def current(self) -> Turn | None:
        return next(iter(self.pending), None)

    def require_turn(self, player_id: int | None) -> None:
        """Raise unless it is this player's turn (the first pending turn)."""
        current = self.current
        if current is None:
            raise RuleError("There is no current turn.")
        if current.player_id != player_id:
            raise RuleError(f"It's {current.name}'s turn.")

    def _add(self, turn: Turn) -> Turn:
        self._turns.append(turn)
        return turn

    def append(self, player_id: int) -> Turn:
        """A turn at the very end of the order (used when enrolling)."""
        seq = max((t.seq for t in self._turns), default=0) + 1
        return self._add(Turn(player_id=player_id, seq=seq))

    def complete_for(self, player_id: int) -> Turn | None:
        """Mark the acting player's earliest pending turn done (else the current turn)."""
        pending = self.pending
        turn = next((t for t in pending if t.player_id == player_id), None) or next(
            iter(pending), None
        )
        if turn:
            turn.done = True
        return turn

    def push_front(self, player_id: int, kind: TurnKind) -> Turn:
        """A new turn at the front of the pending queue (a steal victim goes next)."""
        front = min((t.seq for t in self.pending), default=1)
        return self._add(Turn(player_id=player_id, seq=front - 1, kind=kind))

    def insert(self, player_id: int, mode: InsertMode) -> Turn:
        """Insert a manual turn before or after the current turn. Existing turns are kept."""
        queue = self.pending
        base = queue[0].seq if queue else 1
        new = Turn(player_id=player_id, seq=0, kind=TurnKind.MANUAL)
        queue.insert(mode.position(len(queue)), new)
        for seq, turn in enumerate(queue, base):
            turn.seq = seq
        return self._add(new)

    def shuffle(self) -> None:
        """Randomize the pending original turns among the positions they already occupy."""
        turns = [t for t in self.pending if t.kind == TurnKind.INITIAL]
        positions = sorted(t.seq for t in turns)
        for turn, seq in zip(random.sample(turns, len(turns)), positions, strict=True):
            turn.seq = seq

    def final_round(self) -> list[Turn]:
        """New turns for the final round: every player, in reverse of the original order."""
        if self.pending:
            raise RuleError("Finish all pending turns first.")
        initial = (
            t.player_id for t in sorted(self._turns, key=_order) if t.kind == TurnKind.INITIAL
        )
        order = list(dict.fromkeys(initial))  # unique players, original order
        if not order:
            raise RuleError("No players enrolled.")
        return [
            self._add(Turn(player_id=pid, seq=seq, kind=TurnKind.FINAL))
            for seq, pid in enumerate(reversed(order), 1)
        ]

    def finish(self) -> None:
        """Mark every pending turn done."""
        for turn in self.pending:
            turn.done = True
