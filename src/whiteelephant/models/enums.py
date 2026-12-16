from enum import StrEnum


class Phase(StrEnum):
    """Game phase: ``MAIN`` -> ``FINAL`` -> ``OVER``."""

    MAIN = "main"
    FINAL = "final"
    OVER = "over"

    @property
    def is_main(self) -> bool:
        return self is Phase.MAIN

    @property
    def is_final(self) -> bool:
        return self is Phase.FINAL

    @property
    def is_over(self) -> bool:
        return self is Phase.OVER


class TurnKind(StrEnum):
    INITIAL = "initial"
    STEAL = "steal"  # a victim's follow-up turn
    FINAL = "final"
    MANUAL = "manual"  # inserted by the admin


class InsertMode(StrEnum):
    """Where a manually inserted turn goes, relative to the current turn."""

    BEFORE = "before"
    AFTER = "after"
    REPLACE = "replace"

    @property
    def replaces(self) -> bool:
        return self is InsertMode.REPLACE

    def position(self, queue_length: int) -> int:
        """Index in the pending queue (0 is the current turn) where the new turn goes."""
        match self:
            case InsertMode.AFTER if queue_length:
                return 1
            case _:
                return 0


class StealBlock(StrEnum):
    """Why a gift cannot be stolen right now."""

    OVER = "over"
    FINAL_STOLEN = "final_stolen"
    LOCKED = "locked"
